import os
import re
from youtube_transcript_api import YouTubeTranscriptApi
from google import genai
from google.genai import types
import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings

# Custom embedding function to use Gemini for ChromaDB
class GeminiEmbeddingFunction(EmbeddingFunction):
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.client = genai.Client(api_key=api_key)
        
    def __call__(self, input: Documents) -> Embeddings:
        # Generate embeddings using Google's text-embedding-004 model
        # Using task_type="RETRIEVAL_DOCUMENT" for storing documents
        embeddings = []
        for text in input:
            result = self.client.models.embed_content(
                model="gemini-embedding-001",
                contents=text,
                config=types.EmbedContentConfig(task_type="RETRIEVAL_DOCUMENT")
            )
            embeddings.append(result.embeddings[0].values)
        return embeddings

def extract_video_id(url: str) -> str:
    """Extracts the YouTube video ID from a given URL."""
    # Matches standard and shortened YouTube URLs
    pattern = r'(?:https?:\/\/)?(?:www\.)?(?:youtube\.com\/(?:[^\/\n\s]+\/\S+\/|(?:v|e(?:mbed)?)\/|\S*?[?&]v=)|youtu\.be\/)([a-zA-Z0-9_-]{11})'
    match = re.search(pattern, url)
    if match:
        return match.group(1)
    return None

def get_video_transcript(video_id: str) -> list[dict]:
    """Fetches the transcript, automatically translating to English if necessary."""
    try:
        api = YouTubeTranscriptApi()
        transcript_list = api.list(video_id)
        
        transcript = None
        try:
            # 1. Try to fetch a native or auto-generated English transcript
            transcript = transcript_list.find_transcript(['en', 'en-US', 'en-GB'])
        except Exception:
            # 2. If no English transcript exists, grab the first available language
            # and auto-translate it to English!
            for t in transcript_list:
                if t.is_translatable:
                    transcript = t.translate('en')
                    break
                    
        if transcript is None:
            raise Exception("No translatable or accessible transcripts were found for this video. The creator may have disabled subtitles.")
        
        # Fetch the raw dictionary data
        snippets = transcript.fetch()
        return [{"text": s.text, "start": s.start, "duration": s.duration} for s in snippets]
        
    except Exception as e:
        raise Exception(f"Failed to get or translate transcript: {str(e)}")

def chunk_transcript(transcript_list: list[dict], group_size: int = 20, overlap: int = 5) -> list[dict]:
    """Splits the transcript into chunks of segments with overlap, preserving timestamps."""
    chunks = []
    start_idx = 0
    while start_idx < len(transcript_list):
        end_idx = start_idx + group_size
        segment_group = transcript_list[start_idx:end_idx]
        
        # Combine text
        combined_text = " ".join([item['text'].replace('\n', ' ') for item in segment_group])
        # Use the start time of the first segment in the chunk
        start_time = segment_group[0]['start']
        
        chunks.append({
            'text': combined_text,
            'start': start_time
        })
        
        start_idx += group_size - overlap
    return chunks

def setup_chromadb(chunks: list[dict], api_key: str, collection_name: str = "video_rag"):
    """Initializes ChromaDB, creates a collection, and adds document chunks."""
    # Initialize ChromaDB client (in-memory for simplicity)
    client = chromadb.Client()
    
    # Delete collection if it already exists to start fresh
    try:
        client.delete_collection(collection_name)
    except ValueError:
        pass
        
    # Setup custom Gemini embedding function
    embedding_func = GeminiEmbeddingFunction(api_key)
    
    # Create a new collection
    collection = client.create_collection(
        name=collection_name, 
        embedding_function=embedding_func
    )
    
    # Add chunks to collection
    ids = [f"chunk_{i}" for i in range(len(chunks))]
    documents = [chunk['text'] for chunk in chunks]
    metadatas = [{"start": chunk['start']} for chunk in chunks]
    
    collection.add(
        documents=documents,
        metadatas=metadatas,
        ids=ids
    )
    
    return collection

def generate_suggested_questions(chunks: list[dict], api_key: str) -> list[str]:
    """Generates 3 suggested questions based on the first few chunks of the video."""
    # Take the first 10 chunks to get the gist of the video quickly
    sample_text = " ".join([chunk['text'] for chunk in chunks[:10]])
    
    prompt = f"""
    Based on the following excerpt from a video transcript, generate exactly 3 highly relevant and interesting questions that a user could ask to learn more about the video.
    Return ONLY the 3 questions, separated by newlines. Do not use bullet points, numbering, or introductory text. Just the 3 questions.
    
    Transcript Excerpt:
    {sample_text}
    """
    
    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model='gemini-3-flash-preview',
            contents=prompt
        )
        # Split by newlines, clean up any stray bullet points or numbers
        questions = [q.strip() for q in response.text.split('\n') if q.strip()]
        clean_questions = [re.sub(r'^\d+\.\s*', '', q) for q in questions]
        clean_questions = [re.sub(r'^[-*]\s*', '', q) for q in clean_questions]
        
        # Ensure we only return at most 3
        return clean_questions[:3]
    except Exception:
        # Fallback if the API fails or rate limits
        return [
            "What is the main topic of this video?",
            "Can you summarize the key points?",
            "What is the most surprising fact mentioned?"
        ]

def generate_video_chapters(chunks: list[dict], api_key: str) -> str:
    """Generates a table of contents with timestamps using Gemini."""
    transcript_text = ""
    # Sample the chunks to save tokens but still get the whole timeline
    for i, chunk in enumerate(chunks):
        if i % 2 == 0:
            minutes = int(chunk['start'] // 60)
            seconds = int(chunk['start'] % 60)
            time_str = f"{minutes}:{seconds:02d}"
            transcript_text += f"[{time_str}] {chunk['text']}\n"
    
    prompt = f"""
    Based on the following video transcript which includes timestamps, generate a "Table of Contents" identifying 5-8 major topic shifts in the video.
    Format your response EXACTLY as a simple markdown list:
    - **[MM:SS]** Chapter Title
    - **[MM:SS]** Chapter Title
    
    Do not include any introductory or concluding text. Just the markdown list.
    
    Transcript:
    {transcript_text}
    """
    
    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model='gemini-3-flash-preview',
            contents=prompt
        )
        return response.text.strip()
    except Exception:
        return "- **[0:00]** Video Start\n- **[1:00]** Main Content\n- **[5:00]** Conclusion"

def reformulate_query(query: str, chat_history: list, api_key: str) -> str:
    """Uses Gemini to rewrite the user's query into a standalone search query based on chat history."""
    if not chat_history:
        return query
        
    history_text = ""
    for msg in chat_history:
        role = "User" if msg["role"] == "user" else "Assistant"
        history_text += f"{role}: {msg['content']}\n"
        
    prompt = f"""
    Given the following conversation history and the user's latest question, rewrite the user's question to be a standalone search query that can be understood without the conversation history.
    Do NOT answer the question. ONLY return the rewritten standalone query.
    If the question is already clear on its own, just return it exactly as is.
    
    Chat History:
    {history_text}
    
    Latest Question: {query}
    
    Rewritten Standalone Query:
    """
    
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model='gemini-3-flash-preview',
        contents=prompt
    )
    
    standalone_query = response.text.strip().replace('"', '').replace("'", "")
    return standalone_query

def query_rag(collection, query: str, api_key: str, chat_history: list = None, top_k: int = 3, language: str = "English") -> str:
    """Queries ChromaDB for context and asks Gemini to answer, using chat history."""
    if chat_history is None:
        chat_history = []
        
    # 1. Reformulate the query based on chat history
    standalone_query = reformulate_query(query, chat_history, api_key)
    
    # 2. Retrieve relevant chunks using the STANDALONE query
    results = collection.query(
        query_texts=[standalone_query],
        n_results=top_k
    )
    
    context_chunks = results['documents'][0]
    metadatas = results['metadatas'][0]
    
    context = ""
    for i in range(len(context_chunks)):
        start_time = metadatas[i]['start']
        # Convert seconds to mm:ss format
        minutes = int(start_time // 60)
        seconds = int(start_time % 60)
        time_str = f"{minutes}:{seconds:02d}"
        
        context += f"[Timestamp: {time_str}]\n{context_chunks[i]}\n\n---\n\n"
    
    # Format history for the final prompt
    history_text = "None"
    if chat_history:
        history_text = ""
        for msg in chat_history:
            role = "User" if msg["role"] == "user" else "Assistant"
            history_text += f"{role}: {msg['content']}\n"
    
    # Build language instruction
    language_instruction = ""
    if language and language.lower() != "english":
        language_instruction = f"IMPORTANT: You MUST respond entirely in {language}. Do not use English in your response. However, always write timestamps in the numeric M:SS format (e.g., 2:45, 10:30) — do NOT translate or convert the timestamp format.\n\n"
    
    # Prepare the final prompt for Gemini
    prompt = f"""
    {language_instruction}You are a helpful assistant answering questions about a video based on its transcript.
    Use the following transcript context AND the chat history to answer the user's latest question.
    The context includes timestamps indicating when the information appears in the video.
    When answering, you MUST explicitly cite the relevant timestamp(s) in your response (e.g., "At 2:45, the speaker says...").
    If the answer is not in the context, just say that you don't know based on the video.

    Chat History:
    {history_text}

    Context:
    {context}

    Latest Question: {query}
    """
    
    # Call Gemini to get the answer
    client = genai.Client(api_key=api_key)
    # Using gemini-2.5-flash as it is fast and suitable for this task
    response = client.models.generate_content(
        model='gemini-3-flash-preview',
        contents=prompt
    )
    
    return response.text

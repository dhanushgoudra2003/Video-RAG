# ✍️ ScribeTube AI

**ScribeTube AI** is an intelligent Video RAG (Retrieval-Augmented Generation) application that allows you to "chat" with any YouTube video. It uses Google's Gemini AI to analyze transcripts, provide precise answers, and cite exact timestamps that you can watch instantly.

![ScribeTube UI](https://img.shields.io/badge/UI-Modern_Dark_Mode-blueviolet)
![Gemini AI](https://img.shields.io/badge/AI-Gemini_3_Flash-blue)
![Streamlit](https://img.shields.io/badge/Built_with-Streamlit-FF4B4B)

## ✨ Key Features

- 🧠 **Smart Q&A**: Ask complex questions about video content and get accurate summaries.
- 🕒 **Timestamp Citations**: Clickable links that open the video at the exact moment the answer is mentioned.
- 📚 **Auto-Chapters**: Automatically generates a Table of Contents for long videos.
- 💡 **Suggested Questions**: AI-powered prompts to help you start exploring the video content.
- 📄 **Multi-Format Export**: Save your study guides as **PDF**, **Word (.docx)**, or **Markdown**.
- 📱 **Mobile Responsive**: Optimized UI for both desktop and mobile viewing.

## 🚀 Getting Started

### Prerequisites

- Python 3.9+
- A Google Gemini API Key ([Get it here](https://aistudio.google.com/app/apikey))

### Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/YOUR_USERNAME/ScribeTube-AI.git
   cd ScribeTube-AI
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Setup your API Key:
   - **Local Development**: Create a `.streamlit/secrets.toml` file:
     ```toml
     GEMINI_API_KEY = "your_api_key_here"
     ```
   - **Deployment**: Add `GEMINI_API_KEY` to your hosting platform's secrets (e.g., Streamlit Cloud).

4. Run the app:
   ```bash
   streamlit run app.py
   ```

## 🛠️ Technology Stack

- **Frontend**: Streamlit with custom CSS (Glassmorphism & Animated Gradients)
- **AI Model**: Google Gemini 3 Flash Preview
- **Vector DB**: ChromaDB for fast semantic search
- **Transcript**: `youtube-transcript-api`

## 📄 License

MIT License - feel free to use and modify for your own projects!

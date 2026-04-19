from fpdf import FPDF
from docx import Document
from io import BytesIO
import re

def clean_text(text):
    """
    Cleans text for PDF compatibility by removing characters 
    that aren't in the latin-1 encoding (like most emojis).
    """
    if not text:
        return ""
    # Strip emojis and complex unicode characters that FPDF's default fonts can't handle
    return text.encode('latin-1', 'ignore').decode('latin-1')

def create_pdf(video_id, chapters, messages):
    """Generates a PDF study guide."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    
    # Title
    pdf.set_font("Arial", "B", 18)
    pdf.cell(0, 10, clean_text(f"Video Study Guide"), ln=True, align='C')
    pdf.set_font("Arial", "", 12)
    pdf.cell(0, 10, clean_text(f"Video ID: {video_id}"), ln=True, align='C')
    pdf.ln(10)
    
    # Table of Contents
    if chapters:
        pdf.set_font("Arial", "B", 14)
        pdf.set_fill_color(240, 240, 240)
        pdf.cell(0, 10, " Table of Contents", ln=True, fill=True)
        pdf.ln(5)
        pdf.set_font("Arial", "", 11)
        # Remove markdown bolding ** and other simple tags for cleaner PDF
        clean_chapters = re.sub(r'\*\*', '', chapters)
        pdf.multi_cell(0, 7, clean_text(clean_chapters))
        pdf.ln(10)
        
    # Conversation History
    pdf.set_font("Arial", "B", 14)
    pdf.set_fill_color(240, 240, 240)
    pdf.cell(0, 10, " Conversation History", ln=True, fill=True)
    pdf.ln(5)
    
    for msg in messages:
        role = "User" if msg["role"] == "user" else "AI Assistant"
        pdf.set_font("Arial", "B", 11)
        pdf.set_text_color(100, 100, 100)
        pdf.cell(0, 8, f"{role}:", ln=True)
        
        pdf.set_font("Arial", "", 10)
        pdf.set_text_color(0, 0, 0)
        # Basic markdown cleanup for the PDF
        content = re.sub(r'\*\*', '', msg["content"])
        pdf.multi_cell(0, 6, clean_text(content))
        pdf.ln(4)
        
    return bytes(pdf.output())

def create_docx(video_id, chapters, messages):
    """Generates a Word .docx study guide."""
    doc = Document()
    
    # Title
    doc.add_heading(f'Video Study Guide', 0)
    doc.add_paragraph(f'Video ID: {video_id}')
    doc.add_paragraph(f'Link: https://www.youtube.com/watch?v={video_id}')
    
    # Table of Contents
    if chapters:
        doc.add_heading('Table of Contents', level=1)
        # Simple markdown bolding cleanup
        clean_chapters = re.sub(r'\*\*', '', chapters)
        doc.add_paragraph(clean_chapters)
        
    # Conversation History
    doc.add_heading('Conversation History', level=1)
    for msg in messages:
        role = "You" if msg["role"] == "user" else "AI Assistant"
        h = doc.add_heading(role, level=2)
        # Cleanup markdown bolding
        content = re.sub(r'\*\*', '', msg["content"])
        doc.add_paragraph(content)
        
    target = BytesIO()
    doc.save(target)
    return target.getvalue()

import os
import json
import PyPDF2
import docx
import streamlit as st
import pandas as pd
import plotly.express as px
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from groq import Groq

# Load API config from environment variables (fallbacks)
API_KEY = os.getenv("GROQ_API_KEY")
MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

# Utility Functions
def read_pdf(file):
    pdf_reader = PyPDF2.PdfReader(file)
    text = ""
    for page in pdf_reader.pages:
        text += page.extract_text()
    return text

def read_docx(file):
    doc = docx.Document(file)
    text = ""
    for paragraph in doc.paragraphs:
        text += paragraph.text + "\n"
    return text

def load_resume(uploaded_file):
    if uploaded_file.name.endswith('.pdf'):
        return read_pdf(uploaded_file)
    elif uploaded_file.name.endswith('.docx'):
        return read_docx(uploaded_file)
    else:
        st.error("Unsupported file format")
        return None

def generate_updated_resume(resume_text, match_analysis):
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter,
                            rightMargin=40, leftMargin=40,
                            topMargin=60, bottomMargin=40)
    styles = getSampleStyleSheet()

    # Custom styles
    header_style = styles['Heading1']
    header_style.fontSize = 16
    header_style.spaceAfter = 18
    header_style.textColor = colors.HexColor('#1a1a1a')

    section_header_style = ParagraphStyle(
        name='SectionHeader',
        parent=styles['Heading2'],
        fontSize=13,
        spaceAfter=12,
        textColor=colors.HexColor('#0d47a1'),
        underlineWidth=1,
        underlineOffset=-3
    )

    normal_style = ParagraphStyle(
        name='NormalText',
        parent=styles['Normal'],
        fontSize=10,
        leading=14,
        spaceAfter=6,
    )

    bullet_style = ParagraphStyle(
        name='BulletStyle',
        parent=normal_style,
        bulletFontName='Helvetica',
        bulletFontSize=8,
        bulletIndent=10,
        leftIndent=20
    )

    recommendation_style = ParagraphStyle(
        name='RecommendationStyle',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.HexColor('#00695c'),
        leftIndent=25,
        spaceAfter=4
    )

    content = []
    content.append(Paragraph("Updated Resume", header_style))
    content.append(Spacer(1, 12))

    # Resume Content Parsing
    resume_parts = resume_text.split("\n")
    current_section = ""
    bullets = []

    def flush_bullets():
        for bullet in bullets:
            content.append(Paragraph(f"• {bullet.strip()}", bullet_style))
        bullets.clear()

    common_sections = ['EXPERIENCE', 'EDUCATION', 'SKILLS', 'PROJECTS', 'CERTIFICATIONS', 'SUMMARY', 'OBJECTIVE']

    for line in resume_parts:
        line = line.strip()
        if not line:
            continue

        is_section = line.isupper() or any(section in line.upper() for section in common_sections)

        if is_section:
            flush_bullets()
            current_section = line
            content.append(Spacer(1, 12))
            content.append(Paragraph(current_section, section_header_style))
        else:
            bullets.append(line)

    flush_bullets()

    # ATS Recommendations
    if match_analysis.get('ats_optimization_suggestions'):
        content.append(Spacer(1, 20))
        content.append(Paragraph("ATS Optimization Recommendations", section_header_style))
        content.append(Spacer(1, 10))

        for suggestion in match_analysis['ats_optimization_suggestions']:
            section = suggestion.get('section', '')
            current = suggestion.get('current_content', '')
            suggested = suggestion.get('suggested_change', '')
            keywords = ', '.join(suggestion.get('keywords_to_add', []))
            formatting = suggestion.get('formatting_suggestion', '')
            reason = suggestion.get('reason', '')

            content.append(Paragraph(f"• Section: {section}", recommendation_style))
            if current:
                content.append(Paragraph(f"  Current: {current}", recommendation_style))
            content.append(Paragraph(f"  Suggestion: {suggested}", recommendation_style))
            if keywords:
                content.append(Paragraph(f"  Keywords to Add: {keywords}", recommendation_style))
            if formatting:
                content.append(Paragraph(f"  Formatting: {formatting}", recommendation_style))
            if reason:
                content.append(Paragraph(f"  Reason: {reason}", recommendation_style))
            content.append(Spacer(1, 6))

    doc.build(content)
    buffer.seek(0)
    return buffer

class GroqClient:
    def __init__(self, api_key=None, model=None):
        self.api_key = api_key or API_KEY
        self.model = model or MODEL
        if self.api_key:
            self.client = Groq(api_key=self.api_key)
        else:
            self.client = None

    def chat(self, messages, temperature=0.2, response_format=None):
        if not self.client:
            st.error("Groq API key is required.")
            return None

        try:
            # Prepare the completion parameters
            completion_params = {
                "model": self.model,
                "messages": messages,
                "temperature": temperature,
                "max_completion_tokens": 8192,
                "top_p": 1,
                "stream": False,
                "stop": None
            }

            # Add JSON mode if requested
            if response_format == "json":
                completion_params["response_format"] = {"type": "json_object"}

            completion = self.client.chat.completions.create(**completion_params)
            
            return completion.choices[0].message.content.strip()
        except Exception as e:
            st.error(f"Groq API request failed: {e}")
            return None

class JobAnalyzer:
    def __init__(self, client: GroqClient):
        self.client = client

    @staticmethod
    def _parse_json(raw_content: str, context: str) -> dict:
        if not raw_content:
            return {}
        try:
            return json.loads(raw_content)
        except json.JSONDecodeError:
            st.error(f"AgentRouter returned invalid JSON for {context}.")
            return {}

    def analyze_job(self, job_description: str) -> dict:
        messages = [
            {
                "role": "system",
                "content": (
                    "You analyze job descriptions and return structured JSON. "
                    "Always respond with valid JSON matching the requested schema."
                )
            },
            {
                "role": "user",
                "content": (
                    f"Job description:\n{job_description}\n\n"
                    "Return a JSON object with these fields:\n"
                    "role_title: string\n"
                    "company: string\n"
                    "seniority_level: string\n"
                    "key_responsibilities: array of strings\n"
                    "required_skills: array of strings\n"
                    "preferred_skills: array of strings\n"
                    "tools_and_technologies: array of strings\n"
                    "keywords: array of strings\n"
                    "summary: string"
                )
            }
        ]
        raw = self.client.chat(messages, temperature=0.1, response_format="json")
        return self._parse_json(raw, "job analysis")

    def analyze_resume(self, resume_text: str) -> dict:
        messages = [
            {
                "role": "system",
                "content": (
                    "You analyze resumes and return structured JSON. "
                    "Always respond with valid JSON matching the requested schema."
                )
            },
            {
                "role": "user",
                "content": (
                    f"Resume content:\n{resume_text}\n\n"
                    "Return a JSON object with these fields:\n"
                    "professional_summary: string\n"
                    "core_skills: array of strings\n"
                    "experience_highlights: array of strings\n"
                    "education: array of strings\n"
                    "certifications: array of strings\n"
                    "tools_and_technologies: array of strings"
                )
            }
        ]
        raw = self.client.chat(messages, temperature=0.1, response_format="json")
        return self._parse_json(raw, "resume analysis")

    def analyze_match(self, job_analysis: dict, resume_analysis: dict) -> dict:
        messages = [
            {
                "role": "system",
                "content": (
                    "You compare job descriptions to resumes and return structured JSON. "
                    "Always respond with valid JSON matching the requested schema."
                )
            },
            {
                "role": "user",
                "content": (
                    f"Job analysis:\n{json.dumps(job_analysis, indent=2)}\n\n"
                    f"Resume analysis:\n{json.dumps(resume_analysis, indent=2)}\n\n"
                    "Return a JSON object with these fields:\n"
                    "overall_match_percentage: string (include % sign)\n"
                    "matching_skills: array of objects with skill_name, relevance, strength\n"
                    "missing_skills: array of objects with skill_name, suggestion\n"
                    "experience_match_analysis: string\n"
                    "education_match_analysis: string\n"
                    "recommendations_for_improvement: array of objects with section, recommendation, guidance\n"
                    "ats_optimization_suggestions: array of objects with section, current_content, suggested_change, "
                    "keywords_to_add (array of strings), formatting_suggestion, reason"
                )
            }
        ]
        raw = self.client.chat(messages, temperature=0.2, response_format="json")
        return self._parse_json(raw, "match analysis")

class CoverLetterGenerator:
    def __init__(self, client: GroqClient):
        self.client = client

    def generate_cover_letter(self, job_analysis: dict, resume_analysis: dict, match_analysis: dict,
                              tone: str = "professional") -> str:
        messages = [
            {
                "role": "system",
                "content": (
                    "You write tailored cover letters. "
                    "Use the provided analyses to highlight fit, keep it concise, and match the requested tone."
                )
            },
            {
                "role": "user",
                "content": (
                    f"Tone: {tone}\n\n"
                    f"Job analysis:\n{json.dumps(job_analysis, indent=2)}\n\n"
                    f"Resume analysis:\n{json.dumps(resume_analysis, indent=2)}\n\n"
                    f"Match analysis:\n{json.dumps(match_analysis, indent=2)}\n\n"
                    "Write a cover letter (4-5 short paragraphs) referencing quantified achievements when available."
                )
            }
        ]
        cover_letter = self.client.chat(messages, temperature=0.6)
        return cover_letter or ""

def main():
    st.set_page_config(page_title="LinkedIn Job Application Assistant - HireReady 📝", layout="wide")

    # Sidebar configuration
    api_key_input = st.sidebar.text_input("Groq API Key 🗝️", type="password", value=API_KEY or "")
    model_input = st.sidebar.text_input("Groq Model", value=MODEL)
    
    # Add model selector for common Groq models
    st.sidebar.markdown("### Common Groq Models")
    model_options = [
        "llama-3.3-70b-versatile",
        "llama-3.1-70b-versatile",
        "llama-3.1-8b-instant",
        "mixtral-8x7b-32768",
        "gemma2-9b-it"
    ]
    selected_model = st.sidebar.selectbox("Select Model", model_options, index=0)
    if selected_model:
        model_input = selected_model

    if not api_key_input and not API_KEY:
        st.warning("🔑 Please enter your Groq API key to continue (or set GROQ_API_KEY env var).")
        st.info("Get your free API key at: https://console.groq.com/keys")
        return

    st.title("LinkedIn Job Application Assistant - HireReady 🚀")
    st.markdown("""
    Optimize your job application by analyzing job requirements 📋, 
    matching your resume 📜, and generating tailored cover letters 💌 using Groq AI.
    """)

    client = GroqClient(
        api_key=api_key_input or API_KEY,
        model=model_input or MODEL
    )
    job_analyzer = JobAnalyzer(client)
    cover_letter_gen = CoverLetterGenerator(client)

    # File Upload Section
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Job Description 📋")
        job_desc = st.text_area("Paste the job description here", height=300)

    with col2:
        st.subheader("Your Resume 📜")
        resume_file = st.file_uploader("Upload your resume", type=['pdf', 'docx'])

    if job_desc and resume_file:
        with st.spinner("🔍 Analyzing your application..."):
            # Load and analyze resume
            resume_text = load_resume(resume_file)
            if resume_text:
                # Perform analysis
                job_analysis = job_analyzer.analyze_job(job_desc)
                resume_analysis = job_analyzer.analyze_resume(resume_text)
                match_analysis = job_analyzer.analyze_match(job_analysis, resume_analysis)

                if not job_analysis or not resume_analysis or not match_analysis:
                    st.error("Insufficient data returned from AgentRouter. Please adjust the prompt or try again.")
                    return

                # Display Results
                st.header("Analysis Results 📊")

                # Match Overview
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric(
                        "Overall Match 🎯",
                        f"{match_analysis.get('overall_match_percentage', '0%')}"
                    )
                with col2:
                    st.metric(
                        "Skills Match 🧠",
                        f"{len(match_analysis.get('matching_skills', []))} skills"
                    )
                with col3:
                    st.metric(
                        "Skills to Develop 📈",
                        f"{len(match_analysis.get('missing_skills', []))} skills"
                    )

                # Detailed Analysis Tabs
                tab1, tab2, tab3, tab4, tab5 = st.tabs([
                    "Skills Analysis 📊",
                    "Experience Match 🗂️",
                    "Recommendations 💡",
                    "Cover Letter 💌",
                    "Updated Resume 📝"
                ])

                with tab1:
                    st.subheader("Matching Skills")
                    for skill in match_analysis.get('matching_skills', []):
                        st.success(f"✅ {skill.get('skill_name', 'Skill')}")
                        if skill.get('relevance'):
                            st.caption(f"Relevance: {skill.get('relevance')}")
                        if skill.get('strength'):
                            st.caption(f"Strength: {skill.get('strength')}")

                    st.subheader("Missing Skills")
                    for skill in match_analysis.get('missing_skills', []):
                        st.warning(f"⚠️ {skill.get('skill_name', 'Skill')}")
                        st.info(f"Suggestion: {skill.get('suggestion', '')}")

                    # Skills analysis graph
                    matching_skills_count = len(match_analysis.get('matching_skills', []))
                    missing_skills_count = len(match_analysis.get('missing_skills', []))

                    skills_data = pd.DataFrame({
                        'Status': ['Matching', 'Missing'],
                        'Count': [matching_skills_count, missing_skills_count]
                    })

                    fig = px.bar(skills_data, x='Status', y='Count', color='Status',
                                 color_discrete_sequence=['#5cb85c', '#d9534f'],
                                 title='Skills Analysis')
                    fig.update_layout(xaxis_title='Status', yaxis_title='Count')

                    st.plotly_chart(fig)

                with tab2:
                    st.write("### Experience Match Analysis 🗂️")
                    st.write(match_analysis.get('experience_match_analysis', ''))
                    st.write("### Education Match Analysis 🎓")
                    st.write(match_analysis.get('education_match_analysis', ''))

                with tab3:
                    st.write("### Key Recommendations 🔑")
                    for rec in match_analysis.get('recommendations_for_improvement', []):
                        st.info(f"**{rec.get('recommendation','')}**")
                        st.write(f"**Section:** {rec.get('section','')}")
                        st.write(f"**Guidance:** {rec.get('guidance','')}")

                    st.write("### ATS Optimization Suggestions 🤖")
                    for suggestion in match_analysis.get('ats_optimization_suggestions', []):
                        st.write("---")
                        st.warning(f"**Section to Modify:** {suggestion.get('section','')}")
                        if suggestion.get('current_content'):
                            st.write(f"**Current Content:** {suggestion.get('current_content')}")
                        st.write(f"**Suggested Change:** {suggestion.get('suggested_change','')}")
                        if suggestion.get('keywords_to_add'):
                            st.write(f"**Keywords to Add:** {', '.join(suggestion.get('keywords_to_add', []))}")
                        if suggestion.get('formatting_suggestion'):
                            st.write(f"**Formatting Changes:** {suggestion.get('formatting_suggestion')}")
                        if suggestion.get('reason'):
                            st.info(f"**Reason for Change:** {suggestion.get('reason','')}")

                with tab4:
                    st.write("### Cover Letter Generator 🖊️")
                    tone_option = st.selectbox(
                        "Select tone 🎭",
                        ["Professional 👔", "Enthusiastic 😃", "Confident 😎", "Friendly 👋"]
                    )
                    tone_value = tone_option.split()[0].lower()

                    if st.button("Generate Cover Letter ✍️"):
                        with st.spinner("✍️ Crafting your cover letter..."):
                            cover_letter = cover_letter_gen.generate_cover_letter(
                                job_analysis, resume_analysis, match_analysis, tone_value)
                            st.markdown("### Your Custom Cover Letter 💌")
                            st.text_area("", cover_letter, height=400)
                            st.download_button(
                                "Download Cover Letter 📥",
                                cover_letter,
                                "cover_letter.txt",
                                "text/plain"
                            )

                with tab5:
                    st.write("### Updated Resume 📝")
                    updated_resume = generate_updated_resume(resume_text, match_analysis)

                    # Provide a download button for the updated resume
                    st.download_button(
                        "Download Updated Resume 📥",
                        updated_resume,
                        "updated_resume.pdf",
                        mime="application/pdf"
                    )

if __name__ == "__main__":
    main()
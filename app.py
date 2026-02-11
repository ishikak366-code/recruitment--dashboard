import os
import re
import streamlit as st
import plotly.graph_objs as go
import pandas as pd
from phi.agent import Agent
from phi.model.groq import Groq
import pdfplumber
import docx

# ---------- Page Setup ----------
st.set_page_config(page_title="AI HR Tutor", layout="wide", page_icon="👩‍💼")
st.title("🎓 AI HR Tutor — Recruitment & Selection")
st.caption("An AI tutor that explains candidate-job fit like an HR professor.")

# ---------- Read Secrets ----------
groq_key = st.secrets.get("GROQ_API_KEY", "")
os.environ["GROQ_API_KEY"] = groq_key
st.sidebar.success("✅ Groq key loaded" if groq_key else "⚠️ Groq key missing")

# ---------- Helper: Extract Text ----------
def extract_text_from_file(uploaded_file):
    """Extract plain text from PDF, DOCX, or TXT files."""
    text = ""
    if uploaded_file is not None:
        if uploaded_file.type == "application/pdf":
            with pdfplumber.open(uploaded_file) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
        elif uploaded_file.type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
            doc = docx.Document(uploaded_file)
            for para in doc.paragraphs:
                text += para.text + "\n"
        elif uploaded_file.type == "text/plain":
            text = uploaded_file.read().decode("utf-8")
        else:
            text = "❌ Unsupported file format."
    return text.strip()

# ---------- Helper: Extract Candidate Name ----------
def extract_name(text):
    """Try to extract candidate's name from resume text."""
    if not text:
        return "Unnamed Candidate"
    lines = text.split("\n")
    for line in lines[:10]:
        line_clean = line.strip()
        if line_clean and len(line_clean.split()) <= 4 and not any(c.isdigit() for c in line_clean):
            return line_clean.title()
    return "Unnamed Candidate"

# ---------- Sidebar Inputs ----------
st.sidebar.header("Inputs")

# Upload JD
jd_file = st.sidebar.file_uploader("Upload Job Description (PDF, Word, or TXT)", type=["pdf", "docx", "txt"])
jd_text_from_file = extract_text_from_file(jd_file) if jd_file else ""
jd_text_input = st.sidebar.text_area("Or Paste Job Description")
job_desc = jd_text_from_file if jd_text_from_file else jd_text_input

# Upload resumes
resume_file_1 = st.sidebar.file_uploader("Upload Resume 1", type=["pdf", "docx", "txt"])
resume_file_2 = st.sidebar.file_uploader("Upload Resume 2", type=["pdf", "docx", "txt"])
resume_file_3 = st.sidebar.file_uploader("Upload Resume 3", type=["pdf", "docx", "txt"])

resume1_text_file = extract_text_from_file(resume_file_1) if resume_file_1 else ""
resume2_text_file = extract_text_from_file(resume_file_2) if resume_file_2 else ""
resume3_text_file = extract_text_from_file(resume_file_3) if resume_file_3 else ""

resume1_text_input = st.sidebar.text_area("Or Paste Resume 1")
resume2_text_input = st.sidebar.text_area("Or Paste Resume 2")
resume3_text_input = st.sidebar.text_area("Or Paste Resume 3")

resume1 = resume1_text_file if resume1_text_file else resume1_text_input
resume2 = resume2_text_file if resume2_text_file else resume2_text_input
resume3 = resume3_text_file if resume3_text_file else resume3_text_input

# Extract candidate names automatically
name1 = extract_name(resume1) if resume1 else None
name2 = extract_name(resume2) if resume2 else None
name3 = extract_name(resume3) if resume3 else None

# ---------- Create AI Agent ----------
agent = Agent(
    name="HR-Tutor",
    model=Groq(id="llama-3.3-70b-versatile"),
    instructions=[
        "You are a senior HR professor.",
        "Be concise and crisp — no long essays.",
        "Provide short, clear explanations in 4-6 sentences max.",
        "Focus on quick insights: strengths, weaknesses, and potential.",
        "Do not give hiring advice — only educational analysis."
    ],
    markdown=True,
)

# ---------- Weighted Fit Calculation ----------
def calculate_fit(job_desc, cv):
    jd = job_desc.lower()
    cv_text = cv.lower()

    skill_kw = ["excel", "python", "sql", "analysis", "communication", "leadership",
                "management", "planning", "strategy", "human resources", "recruitment",
                "training", "development", "performance", "project", "reporting"]
    jd_skills = [s for s in skill_kw if s in jd]
    cv_skills = [s for s in skill_kw if s in cv_text]
    skill_match = len(set(jd_skills) & set(cv_skills))
    skill_score = (skill_match / len(jd_skills)) * 100 if jd_skills else 0

    edu_kw = ["mba", "bachelor", "master", "phd", "msc", "bsc", "degree", "diploma"]
    jd_edu = [e for e in edu_kw if e in jd]
    cv_edu = [e for e in edu_kw if e in cv_text]
    edu_match = len(set(jd_edu) & set(cv_edu))
    education_score = (edu_match / len(jd_edu)) * 100 if jd_edu else 0

    exp_patterns = [r"\b\d+\s*\+?\s*years?\b", r"fresher", r"internship",
                    r"senior", r"junior", r"manager", r"lead"]
    jd_exp_patterns = [p for p in exp_patterns if re.search(p, jd)]
    cv_exp_patterns = [p for p in exp_patterns if re.search(p, cv_text)]
    
    total_exp_score = (len(cv_exp_patterns) / len(exp_patterns)) * 100 if exp_patterns else 0
    jd_exp_score = (len(set(jd_exp_patterns) & set(cv_exp_patterns)) / len(jd_exp_patterns) * 100) if jd_exp_patterns else 0

    fit_score = round((skill_score * 0.5) + (education_score * 0.3) + (jd_exp_score * 0.2), 1)

    return fit_score, skill_score, education_score, total_exp_score, jd_exp_score, jd_skills, cv_skills

# ---------- Radar Chart ----------
def radar_chart(skill_score, education_score, jd_exp_score):
    categories = ["Skills", "Education", "Relevant Experience"]
    values = [skill_score, education_score, jd_exp_score]

    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(
        r=values,
        theta=categories,
        fill="toself",
        name="Candidate vs JD Fit",
        line=dict(color="blue")
    ))
    fig.update_layout(
        polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
        showlegend=False,
        height=500
    )
    return fig

# ---------- Bar Chart (Skills Match) ----------
def skill_match_chart(jd_skills, cv_skills):
    match = [k for k in jd_skills if k in cv_skills]
    categories = jd_skills
    values = [1 if k in match else 0 for k in categories]

    fig = go.Figure(go.Bar(
        x=categories,
        y=values,
        marker_color=["green" if v == 1 else "red" for v in values],
        text=["Matched" if v == 1 else "Missing" for v in values],
        textposition="outside"
    ))
    fig.update_layout(
        title="Skill Match Overview",
        yaxis=dict(showticklabels=False, range=[0, 1.2]),
        height=500
    )
    return fig

# ---------- Main Area ----------
if job_desc and (resume1 or resume2 or resume3):
    results = []
    resumes = {name1: resume1, name2: resume2, name3: resume3}

    for name, text in resumes.items():
        if text and name:
            fit_score, skill_score, education_score, total_exp, jd_exp_score, jd_skills, cv_skills = calculate_fit(job_desc, text)
            results.append({
                "name": name,
                "fit": fit_score,
                "skills": skill_score,
                "education": education_score,
                "total_exp": total_exp,
                "relevant_exp": jd_exp_score,
                "jd_skills": jd_skills,
                "cv_skills": cv_skills
            })

    if results:
        # Comparison Table
        st.subheader("📊 Candidate Comparison")
        df = pd.DataFrame([
            {
                "Candidate": r["name"],
                "Overall Fit %": r["fit"],
                "Skills Match %": r["skills"],
                "Education Match %": r["education"],
                "Total Experience %": r["total_exp"],
                "Relevant Experience %": r["relevant_exp"]
            }
            for r in results
        ])

        def highlight_scores(val):
            if isinstance(val, (int, float)):
                if val >= 70:
                    color = "green"
                elif val >= 40:
                    color = "yellow"
                else:
                    color = "red"
                return f"background-color: {color}"
            return ""

        st.dataframe(df.style.applymap(
            highlight_scores, 
            subset=["Overall Fit %", "Skills Match %", "Education Match %", "Total Experience %", "Relevant Experience %"]
        ))

        # Ranking
        ranked = sorted(results, key=lambda x: x["fit"], reverse=True)
        st.success(f"🏆 Best Match: {ranked[0]['name']} with {ranked[0]['fit']}% fit")

        # Individual Charts
        for r in results:
            st.markdown(f"### {r['name']} — {r['fit']}% Fit")
            col1, col2 = st.columns(2)
            with col1:
                st.plotly_chart(radar_chart(r["skills"], r["education"], r["relevant_exp"]), use_container_width=True)
            with col2:
                st.plotly_chart(skill_match_chart(r["jd_skills"], r["cv_skills"]), use_container_width=True)

# ---------- AI Q&A ----------
if st.button("🎓 Explain like an HR professor"):
    if job_desc.strip() and results:
        prompt = f"""Provide a **short and crisp** analysis of candidate fit for the uploaded resumes.

Job Description: {job_desc}

Candidates:
{results}

Instructions:
- Max 5 sentences.
- Focus only on main strengths, weaknesses, and best match.
- Keep it quick, clear, and educational."""
        res = agent.run(prompt)
        st.markdown(getattr(res, "content", str(res)))
    else:
        st.info("Please provide a job description and at least one resume.")


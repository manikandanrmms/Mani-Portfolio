import io, json, os, re
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from openai import OpenAI
from pydantic import BaseModel, Field
from docx import Document
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable, KeepTogether
from reportlab.lib.units import mm

APP_DIR = Path(__file__).resolve().parent
app = FastAPI(title="Mani Career Intelligence API", version="0.1.0")
allowed = os.getenv("FRONTEND_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000").split(",")
app.add_middleware(CORSMiddleware, allow_origins=[x.strip() for x in allowed if x.strip()], allow_credentials=True, allow_methods=["GET", "POST"], allow_headers=["*"])

class TailorRequest(BaseModel):
    company_name: str = Field(min_length=1, max_length=120)
    target_role: str = Field(min_length=1, max_length=160)
    job_description: str = Field(min_length=100, max_length=30000)
    resume_text: str = Field(min_length=200, max_length=30000)

class TailoredResume(BaseModel):
    headline: str
    summary: str
    skills: list[str]
    experience: list[dict]
    education: list[str]
    certifications: list[str]
    matched_keywords: list[str]
    missing_keywords: list[str]
    evidence_gaps: list[str]
    match_assessment: str
    filename: str

@app.get("/health")
def health():
    return {"status": "ok", "service": "Mani Career Intelligence API"}

@app.post("/extract-resume")
async def extract_resume(file: UploadFile = File(...)):
    name = (file.filename or "").lower()
    raw = await file.read()
    if len(raw) > 8 * 1024 * 1024:
        raise HTTPException(413, "Please keep the resume under 8 MB.")
    try:
        if name.endswith(".docx"):
            doc = Document(io.BytesIO(raw))
            text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
            for table in doc.tables:
                for row in table.rows:
                    text += "\n" + " | ".join(cell.text for cell in row.cells)
        elif name.endswith(".txt"):
            text = raw.decode("utf-8", errors="replace")
        elif name.endswith(".pdf"):
            try:
                from pypdf import PdfReader
                reader = PdfReader(io.BytesIO(raw))
                text = "\n".join(page.extract_text() or "" for page in reader.pages)
            except Exception as e:
                raise ValueError("Could not read this PDF. Please upload a text-based PDF or DOCX.") from e
        else:
            raise ValueError("Supported formats: DOCX, PDF and TXT.")
        if len(text.strip()) < 100:
            raise ValueError("Very little text was extracted. Please use a text-based DOCX or PDF.")
        return {"resume_text": text[:30000], "characters": len(text)}
    except ValueError as e:
        raise HTTPException(400, str(e))

@app.post("/tailor")
def tailor(req: TailorRequest):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise HTTPException(503, "The backend is not configured yet. Add OPENAI_API_KEY to the backend environment variables.")
    client = OpenAI(api_key=api_key)
    prompt = f'''You are a careful senior resume strategist. Tailor the candidate's resume to the job description.
NON-NEGOTIABLE TRUTH RULES:
- Use ONLY facts, employers, dates, qualifications, tools, responsibilities and metrics supported by the source resume.
- Never invent skills, years, metrics, certifications, job titles, ownership or outcomes.
- Do not turn a missing requirement into a claimed skill. Put it in missing_keywords or evidence_gaps.
- Preserve all employers, role titles, dates, education and certifications accurately. You may reorder and rewrite, not fabricate.
- Include keywords naturally only where the source supports them.
- Do not claim an ATS score. Give a qualitative match assessment based on evidence and keyword coverage.
- Keep language concise, professional and ATS-readable. No tables, graphics, columns, icons or keyword stuffing.
- Output valid JSON matching the schema exactly.

Company: {req.company_name}
Target role: {req.target_role}
JOB DESCRIPTION:
{req.job_description}

MASTER RESUME:
{req.resume_text}

Return JSON keys: headline (string), summary (string), skills (array of strings), experience (array of objects with employer, role, dates, bullets array), education (array of strings), certifications (array of strings), matched_keywords (array), missing_keywords (array), evidence_gaps (array), match_assessment (string). Do not include unsupported information.'''
    try:
        response = client.responses.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
            input=prompt,
            text={"format": {"type": "json_object"}}
        )
        raw = response.output_text
        data = json.loads(raw)
        safe_company = re.sub(r"[^A-Za-z0-9]+", "_", req.company_name).strip("_") or "Company"
        safe_role = re.sub(r"[^A-Za-z0-9]+", "_", req.target_role).strip("_") or "Product_Owner"
        data["filename"] = f"Manikandan_{safe_role}_{safe_company}"
        data["generated_at"] = datetime.now(timezone.utc).isoformat()
        return data
    except json.JSONDecodeError:
        raise HTTPException(502, "The AI returned an unreadable response. Please try again.")
    except Exception as e:
        raise HTTPException(502, f"AI request failed: {str(e)[:300]}")

def clean(s):
    return str(s or "").replace("\x00", "").strip()

def resume_parts(data):
    story = []
    story.append(Paragraph(clean(data.get("headline")), ParagraphStyle("headline", parent=getSampleStyleSheet()["Title"], fontSize=15, leading=18, alignment=TA_CENTER, textColor=colors.HexColor("#17365D"))))
    story.append(Paragraph("MANIKANDAN R", ParagraphStyle("name", parent=getSampleStyleSheet()["Heading1"], fontSize=19, leading=22, alignment=TA_CENTER, spaceAfter=4)))
    story.append(Spacer(1, 5))
    story.append(Paragraph(clean(data.get("summary")), getSampleStyleSheet()["BodyText"]))
    story.append(Spacer(1, 8))
    def section(title):
        story.append(Paragraph(title.upper(), ParagraphStyle(title, parent=getSampleStyleSheet()["Heading2"], fontSize=10, leading=12, textColor=colors.HexColor("#17365D"), spaceBefore=8, spaceAfter=4)))
        story.append(HRFlowable(width="100%", thickness=.5, color=colors.HexColor("#9FBAD0"), spaceAfter=5))
    section("Core Skills")
    story.append(Paragraph(" • ".join(clean(x) for x in data.get("skills", [])), getSampleStyleSheet()["BodyText"]))
    section("Professional Experience")
    for job in data.get("experience", []):
        heading = f"<b>{clean(job.get('role'))}</b> — {clean(job.get('employer'))} <font color='#555555'>({clean(job.get('dates'))})</font>"
        group = [Paragraph(heading, getSampleStyleSheet()["BodyText"])]
        for bullet in job.get("bullets", []):
            group.append(Paragraph("• " + clean(bullet), getSampleStyleSheet()["BodyText"]))
        group.append(Spacer(1, 4)); story.append(KeepTogether(group))
    if data.get("education"):
        section("Education")
        for x in data["education"]: story.append(Paragraph("• " + clean(x), getSampleStyleSheet()["BodyText"]))
    if data.get("certifications"):
        section("Certifications")
        for x in data["certifications"]: story.append(Paragraph("• " + clean(x), getSampleStyleSheet()["BodyText"]))
    return story

@app.post("/download/docx")
def download_docx(data: dict):
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = sec.bottom_margin = mm(16)
    p = doc.add_paragraph(); p.alignment = 1
    r=p.add_run("MANIKANDAN R"); r.bold=True; r.font.size=__import__('docx').shared.Pt(18)
    p=doc.add_paragraph(clean(data.get("headline"))); p.alignment=1
    doc.add_paragraph(clean(data.get("summary")))
    def heading(t): doc.add_heading(t, level=2)
    heading("Core Skills"); doc.add_paragraph(" • ".join(clean(x) for x in data.get("skills", [])))
    heading("Professional Experience")
    for job in data.get("experience", []):
        p=doc.add_paragraph(); rr=p.add_run(f"{clean(job.get('role'))} — {clean(job.get('employer'))} ({clean(job.get('dates'))})"); rr.bold=True
        for b in job.get("bullets", []): doc.add_paragraph(clean(b), style="List Bullet")
    if data.get("education"):
        heading("Education")
        for x in data["education"]: doc.add_paragraph(clean(x), style="List Bullet")
    if data.get("certifications"):
        heading("Certifications")
        for x in data["certifications"]: doc.add_paragraph(clean(x), style="List Bullet")
    buf=io.BytesIO(); doc.save(buf); buf.seek(0)
    filename=clean(data.get("filename", "Manikandan_Product_Owner_Resume"))+".docx"
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document", headers={"Content-Disposition": f'attachment; filename="{filename}"'})

@app.post("/download/pdf")
def download_pdf(data: dict):
    buf=io.BytesIO(); pdf=SimpleDocTemplate(buf, pagesize=A4, rightMargin=17*mm, leftMargin=17*mm, topMargin=15*mm, bottomMargin=15*mm)
    pdf.build(resume_parts(data)); buf.seek(0)
    filename=clean(data.get("filename", "Manikandan_Product_Owner_Resume"))+".pdf"
    return StreamingResponse(buf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{filename}"'})

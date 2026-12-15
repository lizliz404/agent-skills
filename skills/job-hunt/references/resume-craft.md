# Resume Co-Build, Audit & Clean Artifact Guide

> Read this reference in **Step 2** when the user has **no resume yet** (co-build together) or has an **existing resume** and wants an honest audit & sharpening before applying.
> Skip if the user already has a solid resume and explicitly asks to go straight to finding roles or sending.

---

## 1. Branch A — No Resume Yet (Conversational Co-Build)

Do not hand the user a blank form. Build the resume through 2–3 light, natural turns (1 question per turn, wait for their answer):

1. **Raw background first**: ask them to tell you in plain speech what they have done — school/major or recent jobs, plus 2–3 things they actually built, shipped, ran, or led (links, side projects, internships, campus/community work all count).
2. **Pull out concrete proof**: for each experience that sounds vague ("负责运营/参与开发"), ask 1 targeted follow-up to surface the real deliverable, scale, or before/after change (numbers, live URLs, shipped tools, problems solved). Never invent metrics or titles.
3. **Draft & confirm**: assemble a clean 1-page structured draft (Education/Profile → 2–4 high-signal Projects/Experiences → Skills/Links), show it to the user, and iterate once on anything that feels inaccurate or under-sold before exporting to PDF.

---

## 2. Branch B — Existing Resume (Audit, Correct & Sharpen)

Read the user's resume first (PDF, Word, Markdown, or pasted text). Give a crisp, honest diagnosis before rewriting — focus on whether the resume presents the person **solidly, concretely, and credibly** (踏踏实实、满满当当), not cosmetic buzzword polish:

1. **Signal vs filler check**: flag empty self-praise ("学习能力强", "抗压能力强", "热爱 AI", "深度参与") and replace with observable actions, artifacts, or outcomes.
2. **Buried strengths / missing links**: spot projects, GitHub repos, live demos, articles, or shipped work that the user downplayed or forgot to link — ask 1–2 specific questions to pull out the real meat.
3. **Role alignment (without faking)**: reorder bullets so the most relevant evidence for their target role sits in the top half of page 1; trim unrelated clutter that dilutes the main story.
4. **Fact fidelity**: never fabricate metrics, employers, or skills. Mark any unverified gap with a bracketed prompt for the user to fill in.

---

## 3. Export, Hosted Link & NDA Gate (Both Branches)

1. **Clean PDF**: render from a structured source (HTML/CSS + print-to-PDF, TOML + build script, or cloud sandbox) with clean typography, generous whitespace, and selectable text. Use a normal filename (`姓名-简历.pdf`, never `v3_final_2026.pdf`).
2. **Hosted public HTTPS link**: also place the same PDF at a stable public URL (personal site, portfolio, or unlisted Drive link) and verify it opens logged out.
   - ChatGPT and Claude native Gmail connectors cannot practically attach a newly generated PDF to outgoing mail; the hosted link (or saving a draft + manual attach) prevents sending empty-attachment applications.
3. **Positive & negative pre-send check**:
   - **Positive**: name, contact info (WeChat/phone/email), and public links all work and match.
   - **Negative (NDA gate)**: zero confidential client names, internal codenames, unreleased metrics, or private tokens in the PDF, filename, hosted URL, or email copy. If hit, stop and redact before sending.

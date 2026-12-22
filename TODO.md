# ResumAI — Project TODO

**Project:** AI-Powered Resume Intelligence & ATS Platform

**Objective:** Build an AI-powered platform to scan, evaluate, score and optimize resumes based on resume quality, ATS compatibility and specific job descriptions.

---

## 1. Project Setup
- [ ] Repository and folder structure.
- [ ] Frontend and backend configuration.
- [ ] Environment variables and dependencies.
- [ ] Git and development workflow.
- [ ] Common coding conventions and documentation.

## 2. Frontend Development

### Landing & Authentication
- [ ] Landing page.
- [ ] Login and registration.
- [ ] Forgot/reset password.
- [ ] Supabase authentication.
- [ ] Session and route management.

### User Interface
- [ ] Guest user workflow.
- [ ] Authenticated user dashboard.
- [ ] Resume upload interface.
- [ ] Drag-and-drop and file selection.
- [ ] Previously uploaded resume selection.
- [ ] Job description and role input.
- [ ] Resume preview.
- [ ] Analysis progress interface.
- [ ] Results dashboard.
- [ ] Responsive UI, animations and error states.

## 3. Backend Development
- [ ] FastAPI setup and configuration.
- [ ] Authentication and authorization.
- [ ] Resume upload and file management APIs.
- [ ] Document processing and extraction.
- [ ] Resume parsing service.
- [ ] Job description processing.
- [x] Resume analysis orchestration.
- [x] Scoring and recommendation services.
- [ ] Workspace and history APIs.
- [ ] Profile management APIs.

## 4. Resume Intelligence Engine
- [ ] PDF and DOCX parsing.
- [ ] Structured information extraction.
- [x] Resume quality evaluation.
- [x] Formatting and readability analysis.
- [x] ATS compatibility simulation.
- [x] Keyword and skill analysis.
- [x] Job description analysis.
- [x] Resume-JD matching.
- [ ] Overall and category-wise scoring.
- [x] Improvement recommendations.
- [x] No-improvements-needed evaluation.

## 5. AI Integration
- [x] Groq API integration.
- [x] LLM-based resume evaluation.
- [x] Contextual JD analysis.
- [x] Semantic skill and experience matching.
- [x] Recommendation generation.
- [x] Structured AI responses and validation.
- [x] Hallucination prevention and reliability checks.

## 6. Database & Storage
- [ ] Supabase PostgreSQL configuration.
- [ ] User profiles.
- [ ] Workspaces.
- [ ] Resumes.
- [ ] Resume versions/history.
- [ ] Job descriptions.
- [x] Resume analyses and results.
- [ ] Supabase Storage integration.
- [ ] Database relationships and migrations.
- [ ] Row Level Security and user data isolation.

## 7. User Management & Workspaces
- [x] Guest analysis without registration.
- [ ] Authenticated user profiles.
- [ ] Professional information collection.
- [ ] GitHub, LinkedIn, LeetCode and portfolio URL storage.
- [ ] Workspace creation and management.
- [ ] Previous resume and analysis history.
- [ ] Resume retrieval and deletion.

## 8. Testing & Validation
- [ ] Frontend testing.
- [ ] Backend API testing.
- [ ] Authentication testing.
- [ ] Document extraction testing.
- [x] Resume scoring and ATS validation.
- [x] AI recommendation validation.
- [ ] Database and security testing.
- [ ] End-to-end workflow testing.

## 9. Security & Performance
- [ ] Secure authentication and authorization.
- [ ] File validation and secure storage.
- [ ] API and database security.
- [x] AI input/output validation.
- [ ] Error handling and logging.
- [ ] API usage and performance optimization.
- [ ] Guest file cleanup and data privacy.

## 10. Deployment & DevOps
- [ ] Frontend deployment.
- [ ] Backend deployment.
- [ ] Production Supabase configuration.
- [ ] Environment configuration.
- [ ] CI/CD pipeline.
- [ ] Production testing and monitoring.

---

## 11. Future Scope — Not Part of MVP

### LaTeX Resume Builder
- [ ] LaTeX template integration.
- [ ] Resume generation and editing.
- [ ] Live PDF preview.
- [ ] AI-assisted resume customization.
- [ ] Resume version management.

### External Profile Integrations
- [ ] GitHub account integration and analysis.
- [ ] LinkedIn integration and analysis.
- [ ] LeetCode integration and analysis.
- [ ] Portfolio analysis.
- [ ] Automatic professional information extraction.
- [ ] Profile-based resume customization.

### Advanced AI Features
- [ ] RAG-based knowledge retrieval.
- [ ] LangGraph-based AI workflows.
- [ ] Company-specific intelligence.
- [ ] Advanced career and job recommendations.

**Note:** For the current MVP, only collect and store external profile URLs and professional information. Do not implement actual external integrations, profile analysis, LaTeX generation or editing.

---

## Development Guidelines

- [ ] Follow the root `AGENTS.md`.
- [ ] Keep implementations modular and maintainable.
- [ ] Avoid overengineering and unnecessary dependencies.
- [ ] Preserve existing developer changes.
- [ ] Make frequent, meaningful Git commits.
- [ ] Push only when explicitly instructed.
- [ ] Create PRs only when explicitly instructed.
- [ ] Update this TODO when features are implemented and verified.

**Primary Goal:** Deliver a complete, secure and reliable resume-scanning platform that provides meaningful analysis and recommendations while respecting the user's existing resume and professional work.
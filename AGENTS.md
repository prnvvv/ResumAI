# AGENTS.md

# Project Overview

An AI-powered Resume Intelligence and Builder Platform that helps users analyze, evaluate, optimize, and customize resumes for specific companies, job roles, and job descriptions.

The platform combines resume scanning, ATS compatibility simulation, job matching, personalized recommendations, and an AI-powered LaTeX resume builder.

## 1. Core Product Features

### 1.1 Guest Access
- Users can access resume scanning without creating an account.
- Guests can upload resumes and receive complete analysis results.
- Guest analyses are temporary and are not saved as permanent user history.
- Registration must never be mandatory for basic resume analysis.

### 1.2 User Authentication and History
- Users can register and log in.
- Authenticated users can access their previous analyses and workspaces.
- Users can continue working on previous resumes or start new analyses.
- Each user's information and work must remain private.

### 1.3 Resume Intelligence and ATS Analysis
- Support PDF and DOCX resume uploads.
- Extract structured information, including education, experience, projects, skills, certifications and achievements.
- Evaluate resume structure, formatting, readability, grammar and content quality.
- Simulate ATS parsing compatibility and keyword coverage.
- Compare resumes against optional job descriptions.
- Generate overall and category-wise scores with supporting explanations.
- Identify genuine weaknesses and provide actionable recommendations.

### 1.4 Professional Profile
Authenticated users can maintain a centralized professional profile containing:
- Personal and contact information.
- Education and academic details.
- Professional experience and internships.
- Projects and technical skills.
- GitHub, LinkedIn, LeetCode and portfolio links.
- Certifications and credentials.
- Achievements, publications, patents and extracurricular activities.

Use this profile as the primary source of information for resume generation.

### 1.5 AI-Powered LaTeX Resume Builder
- Allow authenticated users to create resumes using LaTeX.
- Provide professionally designed and ATS-conscious templates.
- Populate resumes using information from their professional profile.
- Support direct LaTeX source editing.
- Provide natural-language AI-assisted resume editing.
- Generate company- and JD-specific resume versions.
- Display live or promptly refreshed PDF previews.
- Allow users to download finalized resumes.

### 1.6 Resume Version Management
- Maintain a master resume and multiple tailored versions.
- Preserve historical resume versions and their LaTeX source.
- Allow users to compare and restore previous versions.
- Associate resume versions with relevant companies, roles and job descriptions.
- Never overwrite historical versions when saving new changes.

### 1.7 AI Resume Copilot
- Understand user instructions and modify relevant resume sections.
- Use the professional profile and target JD as context.
- Recommend relevant projects, skills and achievements.
- Improve bullet points and descriptions without inventing information.
- Explain proposed modifications.
- Allow users to accept or reject individual suggestions.

### Future-Scope Features: LaTeX & Profile Integrations

LaTeX-based resume generation and editing, along with integrations for external profiles such as GitHub, LinkedIn, LeetCode, and personal portfolios, are explicitly out of scope for the current MVP. For now, the application may collect and securely store users' profile URLs and relevant professional information for future use. Do not implement external account authentication, API connections, profile analysis, automatic synchronization, or resume customization based on external profile data. Similarly, do not implement LaTeX compilation, source editing, or LaTeX-based resume generation. Keep the existing architecture modular enough to accommodate these capabilities in a future phase, without prematurely building or overengineering them.

## 2. Fundamental Product Principles

These principles are mandatory and must guide every implementation decision.

1. Analyze before recommending.
2. Do not recommend changes merely to generate suggestions.
3. Respect the user's existing resume and professional work.
4. If a resume is already strong and suitable, explicitly communicate that no changes are necessary.
5. Never fabricate skills, achievements, certifications, experience, metrics or qualifications.
6. Distinguish between actual deficiencies and optional enhancements.
7. Every recommendation must have a clear justification.
8. Preserve original uploaded documents and historical versions.
9. AI-generated changes must require user approval before being applied.
10. Do not modify the user's master professional profile automatically.
11. Job descriptions must be optional for general resume analysis.
12. Never claim to reproduce the exact screening decisions or scoring algorithms of external ATS products.

## 3. Database and Data Management

Use SQLite through Supabase - Sqlalchemy and Alembic

The initial application schema consists of:

- `user_profiles` — Centralized professional information.
- `workspaces` — Company-, role- or purpose-specific workspaces.
- `resumes` — Current resume documents and LaTeX source.
- `resume_versions` — Historical resume snapshots.
- `job_descriptions` — Target job descriptions and extracted requirements.
- `resume_analyses` — Resume quality, ATS and job-match results.
- `resume_templates` — Managed LaTeX templates.

Optional future tables:
- `profile_integrations` — External account integrations and synchronization.

Additional rules:
- Use Supabase Auth's existing `auth.users` table.
- Use UUID primary keys and appropriate foreign keys.
- Use JSONB for naturally nested profile and analysis information where appropriate.
- Store original documents and generated PDFs in Supabase Storage.
- Store file references in PostgreSQL, not binary document contents.
- Enable Row Level Security on user-owned tables.
- Validate ownership on the backend; never rely exclusively on frontend authorization.
- Guest processing must not create permanent user records or persistent resume history.

Avoid unnecessary tables, duplicated data and premature database abstraction.

## 4. Engineering and Development Guidelines

- Follow a modular, maintainable and service-oriented architecture.
- Keep frontend, backend, database and AI responsibilities separated.
- Use clear naming conventions and consistent project structure.
- Prefer reusable components and services over duplicated implementations.
- Use strong typing and structured API request/response schemas.
- Validate user input and external data.
- Handle failures, malformed documents and unavailable AI services gracefully.
- Implement appropriate logging and error handling.
- Never expose API keys, credentials, tokens or sensitive user data.
- Use environment variables for configuration.
- Maintain backward compatibility wherever reasonably possible.
- Avoid unnecessary dependencies and abstractions.
- Write meaningful tests for implemented features.
- Do not introduce unrelated changes while implementing a specific feature.

### AI Engineering Guidelines

- Use deterministic algorithms for scoring, validation and exact matching wherever appropriate.
- Use LLMs for contextual analysis, semantic evaluation and recommendations.
- Use structured outputs and validate all AI responses.
- Treat uploaded documents and external content as untrusted input.
- Never execute arbitrary LaTeX or user-provided code without appropriate isolation.
- Keep AI prompts modular and reusable.
- Avoid unnecessary LLM calls and repeated processing.
- Keep the architecture extensible for future LangGraph workflows and RAG integration, without introducing RAG prematurely.

## 5. GitHub and Version Control Rules

These rules are mandatory.

### Commits
- Make frequent, meaningful and logically grouped commits.
- Commit after completing coherent implementation units.
- Use clear, descriptive commit messages.
- Prefer conventional commit prefixes where appropriate:
  - `feat:` New functionality.
  - `fix:` Bug fixes.
  - `refactor:` Code restructuring.
  - `docs:` Documentation updates.
  - `test:` Test-related changes.
  - `chore:` Maintenance tasks.
- Avoid giant commits containing unrelated changes.
- Do not commit generated files, secrets, credentials or local environment files.
- Review the Git diff before committing.
- Do not include AI attribution or co-author trailers in commits.

### Branching
- Work on the currently designated development branch unless explicitly instructed otherwise.
- Do not directly modify `main` or other protected branches.
- Create feature branches when appropriate.
- Do not overwrite, reset or delete existing branches without explicit authorization.
- Do not discard uncommitted user changes.

### Push and Pull Request Restrictions

**Pushing and creating Pull Requests require explicit user authorization.**

- Never push commits automatically.
- Never create a Pull Request automatically.
- Never merge a Pull Request automatically.
- Do not assume that permission to implement a feature includes permission to push or create a PR.
- Complete local implementation and commits when requested, but leave them local until explicitly instructed to push.
- Only push when the user explicitly requests a push.
- Only create a PR when the user explicitly requests PR creation.
- If push or PR instructions are ambiguous, ask for confirmation.

### Repository Safety
- Inspect repository status before making changes.
- Preserve existing work and user modifications.
- Never force-push unless explicitly authorized.
- Never run destructive Git operations without explicit authorization.
- Do not rewrite Git history without permission.
- Verify the final working tree and commit status after implementation.

## 6. Implementation Workflow

For every assigned task:

1. Inspect the relevant existing code before modifying it.
2. Understand existing architecture and dependencies.
3. Identify the smallest appropriate implementation scope.
4. Plan changes before making significant modifications.
5. Implement without breaking existing functionality.
6. Run relevant tests, linting and type checks.
7. Fix regressions introduced by the changes.
8. Review the final diff for unrelated modifications.
9. Make meaningful local commits when implementation is complete.
10. Summarize changes, files affected, tests performed and remaining issues.

Do not assume a feature is missing without inspecting the existing implementation.

Do not unnecessarily rewrite working modules when incremental changes are sufficient.

## 7. General Instructions

- Prioritize correctness, maintainability, security and simplicity.
- Avoid overengineering.
- Do not implement speculative features without a clear requirement.
- Follow existing project conventions unless there is a justified reason to change them.
- Keep the UI clean, consistent, accessible and responsive.
- Ensure loading, empty, success and error states are properly handled.
- Never claim that functionality is complete without verifying its implementation.
- Clearly communicate assumptions, limitations and incomplete work.

**Primary objective:** Build a reliable, explainable and user-respecting resume intelligence platform that provides genuine value without unnecessarily modifying the user's work.
from __future__ import annotations

from ..models import OutreachLead


def generate_outreach(
    lead: OutreachLead | None,
    company_name: str,
    recipient_name: str,
    technical_focus: str,
    suggested_project: str,
    candidate_name: str,
    candidate_background: str,
    github_url: str,
) -> dict:
    comp = (lead.company_name if lead else company_name) or "Team"
    recipient = (lead.named_contacts if lead and lead.named_contacts else recipient_name) or "Hiring Team"
    focus = (lead.technical_focus if lead and lead.technical_focus else technical_focus) or "applied AI and software systems"
    project = (lead.suggested_mini_project if lead and lead.suggested_mini_project else suggested_project) or (
        f"Build a reproducible evaluation benchmark or prototype around {focus}."
    )
    caveat = (
        lead.contact_caveat
        if lead and lead.contact_caveat
        else "Verify official contact channel before sending; do not scrape personal emails."
    )
    gh_part = f" | GitHub: {github_url}" if github_url else ""

    subject = f"Remote internship inquiry + scoped prototype idea for {comp}"
    body = (
        f"Hello {recipient},\n\n"
        f"I am {candidate_name}, a {candidate_background}. I have been following {comp}'s work on {focus} "
        f"and would love to explore a paid remote internship or project collaboration.\n\n"
        f"To demonstrate relevant skills upfront, I would like to build and share a concise scoped prototype: "
        f"{project}\n\n"
        f"Would your team be open to reviewing a short prototype or discussing an internship opportunity?\n\n"
        f"Best regards,\n{candidate_name}{gh_part}"
    )

    return {
        "company_name": comp,
        "recipient": recipient,
        "subject": subject,
        "draft": body,
        "suggested_mini_project": project,
        "contact_caveat": caveat,
        "human_approval_required": True,
    }

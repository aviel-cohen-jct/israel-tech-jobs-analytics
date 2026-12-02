"""Title classification with the real config/roles.yaml, on real titles from the collected data.

Each case documents a decision about the taxonomy (SRS D-15, Q-03).
"""

import pytest

from jobmarket.processing.roles import RoleClassifier, load_roles


@pytest.fixture(scope="module")
def classifier():
    return RoleClassifier(load_roles())


@pytest.mark.parametrize(
    ("title", "category", "is_tech"),
    [
        ("Senior Backend Engineer, Voice AI", "Backend", True),  # Backend before AI
        ("Front-End Team lead", "Frontend", True),  # "-" is a space
        ("AI Fullstack Engineer - Competitive Intelligence", "Full Stack", True),
        ("macOS/iOS SW Engineer", "Mobile", True),
        ("Senior Data Engineer (Infrastructure)", "Data Engineering", True),
        ("Senior GenAI Engineer", "AI Engineering", True),
        ("Product Analyst", "Data Analysis", True),
        ("Threat Detection Researcher (Windows/Linux/MacOS)", "Security", True),
        ("Senior Site Reliability Engineer (SRE)", "DevOps & Infrastructure", True),
        ("Automation Engineer", "QA & Automation", True),
        ("IT Support Specialist", "IT", True),
        ("Salesforce Engineer", "IT", True),  # "sales" does not match "Salesforce"
        ("Software Engineer – CTO Office", "Software Engineering", True),
        ("VP R&D", "Software Engineering", True),
        # The role word beats the subject word:
        ("Product Manager - AI Security", "Product", False),
        ("Senior Data Product Manager", "Product", False),
        ("Product Designer", "Design", False),
        ("Product Marketing Manager", "Marketing", False),
        ("Sales Engineer", "Sales & Customer Success", False),
        ("Product, AI & Data Protection Counsel", "Legal", False),
        ("Senior FP&A Analyst", "Finance", False),
        ("Senior Talent Acquisition Partner", "HR & Recruiting", False),
        ("Office Admin", "Operations & Admin", False),
        # Added after the Phase 4a companies (2026-11-16):
        ("Search User Acquisition Manager", "Marketing", False),
        ("Growth Lead", "Marketing", False),
        ("Product Group Lead", "Product", False),
        ("VP Data", "Data Engineering", True),
        ("Head of Supply Chain, easyplant", "Operations & Admin", False),
        ("Hardware Validation & Automation Student", "QA & Automation", True),
        # Added after the Phase 4b (Ashby) companies:
        ("Data Warehouse Tech Lead", "Data Engineering", True),
        ("Compliance Manager", "Legal", False),
        ("Product Economy Manager", "Product", False),
        ("Market Researcher", "Marketing", False),
        ("Team Lead R&D, Monetization", "Software Engineering", True),  # not Product
        # Added after the Phase 4c (Lever) companies:
        ("Head of MIS", "IT", True),
        ("Senior Global Corporate Program Management", "Product", False),
        ("General Application (Israel)", "Other", False),
        # 2026-12-02: "Data Science & AI" split in two. All 28 open titles of the old category.
        # Data Science & ML: models, statistics, research.
        ("Data Scientist", "Data Science & ML", True),
        ("Junior Data Scientist", "Data Science & ML", True),
        ("Senior Data Scientist", "Data Science & ML", True),
        ("Applied Data Scientist Expert", "Data Science & ML", True),
        ("Senior Data Scientist - AI Research & Reliability", "Data Science & ML", True),
        ("Staff Data Scientist- Foundation Models", "Data Science & ML", True),
        ("Decision Scientist", "Data Science & ML", True),
        ("Machine Learning Engineer", "Data Science & ML", True),
        ("Staff ML Research Engineer", "Data Science & ML", True),
        ("Staff ML Research Scientist", "Data Science & ML", True),
        ("Applied AI Researcher", "Data Science & ML", True),
        ("Senior Algorithms Developer", "Data Science & ML", True),
        ("Senior Algorithms Researcher", "Data Science & ML", True),
        # AI Engineering: software engineers who build products with AI (LLMs, agents).
        ("AI Engineer", "AI Engineering", True),
        ("AI Developer", "AI Engineering", True),
        ("Gen AI Engineer", "AI Engineering", True),
        ("Agentic AI Engineer - Product Support", "AI Engineering", True),
        ("AI Platform Engineer, VibeOps", "AI Engineering", True),  # not DevOps (platform engineer)
        ("Software Architect, AI Applications", "AI Engineering", True),
        ("Staff Software Engineer — AI Enablement Group", "AI Engineering", True),
        ("Senior AI Solutions Builder", "AI Engineering", True),  # an older (closed) job
        # The bare word "AI" no longer decides: it appears in titles of every field.
        # "(AI)" is the team's name, not the job:
        ("Senior Software Engineer – Cato Apps Team (AI)", "Software Engineering", True),
        ("AI-Native Pod Leader — Payoneer R&D", "Software Engineering", True),
        ("IT Manager, AI Ops", "IT", True),
        ("Director of Business Technology & AI Ops", "IT", True),
        ("Director, AI Governance & Responsible AI", "Legal", False),
        # 2026-12-02: new titles that fell to "Other". Specific phrases only, never a lone word
        # ("data", "assistant", "creative", "researcher" mean different jobs in different titles).
        ("Senior Optimization Researcher", "Data Science & ML", True),
        ("Data & Solutions Team Lead", "Data Engineering", True),  # manages data engineers
        ("Product Builder", "Product", False),  # owns a product end to end, measured by revenue
        ("Strategic Programs Manager", "Product", False),
        ("Technical Support Specialist", "Sales & Customer Success", False),
        ("Deal Desk Team Lead", "Sales & Customer Success", False),
        ("Director Revenue Growth, easyplant", "Sales & Customer Success", False),
        ("Social Media Manager", "Marketing", False),
        ("Creative Director, Oasis", "Design", False),
        ("Executive Assistant, CTO & Product", "Operations & Admin", False),  # not Product
        ("Office Coordinator", "Operations & Admin", False),
        ("IT Technical Support Specialist", "IT", True),  # "it" beats "technical support"
        # Analysts of the company's own systems are IT, not data analysis:
        ("Business Applications System Analyst- Maternity Leave Cover", "IT", True),
        ("IS Business Analyst", "IT", True),  # IS = information systems
        ("Business Data Analyst", "Data Analysis", True),  # but this one analyses data
        ("Decision Analyst", "Data Analysis", True),
    ],
)
def test_role_category(classifier, title, category, is_tech):
    info = classifier.classify(title)
    assert (info.role_category, info.is_tech) == (category, is_tech)
    assert info.classified == (category != "Other")


@pytest.mark.parametrize(
    ("title", "seniority"),
    [
        ("Senior Backend Engineer", "Senior"),
        ("Expert Frontend Engineer", "Senior"),
        ("Staff Data Scientist", "Staff / Principal"),
        ("Backend Platform Team Leader", "Team Lead"),
        ("Software Engineering Manager", "Manager"),
        ("Senior Director of Quality", "Director+"),  # the highest level mentioned wins
        ("Head of AI Security", "Director+"),
        ("Product Manager", "Not specified"),  # "Manager" here is the job, not a level
        ("Tax Manager", "Not specified"),
        ("Backend Engineer", "Not specified"),
    ],
)
def test_seniority(classifier, title, seniority):
    assert classifier.classify(title).seniority == seniority


@pytest.mark.parametrize(
    ("title", "employment_type"),
    [
        ("Recruiter (Maternity Leave cover for 8 months)", "Temporary"),
        ("Bookkeeper - temporary position (Herzliya)- 2904", "Temporary"),
        ("Product Security Architect- 9-month temp position", "Temporary"),
        ("Employee Experience Specialist- Part Time", "Part-time"),
        ("Senior Backend Engineer", "Full-time"),
    ],
)
def test_employment_type(classifier, title, employment_type):
    assert classifier.classify(title).employment_type == employment_type

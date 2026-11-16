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
        ("Senior GenAI Engineer", "Data Science & AI", True),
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

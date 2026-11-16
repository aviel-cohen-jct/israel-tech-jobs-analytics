"""Technology extraction with the real config/technologies.yaml.

Most cases are real sentences from the collected job descriptions; each documents a decision.
"""

import pytest

from jobmarket.processing.technologies import TechnologyExtractor, load_technologies


@pytest.fixture(scope="module")
def extract():
    return TechnologyExtractor(load_technologies()).extract


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # Symbols are part of the name.
        ("Strong backend experience in Java, Scala, C#, or TypeScript",
         {"Java", "Scala", "C#", "TypeScript"}),
        ("Native code (C, C++), .NET (C# etc), Python, Node.JS",
         {"C", "C++", ".NET", "C#", "Python", "Node.js"}),
        ("Knowledge of Go, Rust, or C/C++", {"Go", "Rust", "C", "C++"}),
        ("Proficiency in Swift and Objective-C", {"Swift", "Objective-C"}),  # not "C"
        ("frontend using React with TypeScript", {"React", "TypeScript"}),
        ("JavaScript and Java", {"JavaScript", "Java"}),  # "Java" not inside "JavaScript"
        ("advanced SQL (MSSQL/Oracle/MySQL/PostgreSQL)",
         {"SQL", "SQL Server", "Oracle DB", "MySQL", "PostgreSQL"}),
        # Longer names are used up first.
        ("Java/Spring Boot, Kafka, Spark/Flink", {"Java", "Spring", "Kafka", "Spark", "Flink"}),
        ("tools like Cursor or Claude Code", {"Cursor", "Claude Code"}),  # not also "Claude"
        ("AI tools such as Claude, codex", {"Claude", "Codex"}),
        ("React Native apps", {"React Native"}),  # not also "React"
        ("Oracle HCM, Greenhouse", {"Oracle HCM"}),  # not the Oracle database
        ("Gemini and VertexAI", {"Gemini", "Vertex AI"}),
        ("Kubernetes (K8s), EKS", {"Kubernetes"}),  # aliases count once
    ],
)
def test_finds_technologies(extract, text, expected):
    assert extract(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "join our expanding R&D team",  # no R, no D
        "serve as the go to technical resource",  # "go" the verb
        "we are looking for a Go To Market (GTM) lead",
        "You will excel in this role",  # "excel" the verb
        "We encourage our employees to express their personality",  # not Express.js
        "redefining security for the AI era",  # AI is a concept, not a named technology
        "the rest of the customer journey",
        "threat actors, malware, phishing, C&C",  # command-and-control, not C
        "a mouse cursor",  # lowercase: not the Cursor editor
        "WalkMe, an SAP company, pioneered",  # company boilerplate, not a requirement
        "to spark curiosity",  # lowercase: not Apache Spark
    ],
)
def test_ignores_ordinary_words(extract, text):
    assert extract(text) == set()


def test_empty(extract):
    assert extract(None) == set()
    assert extract("") == set()

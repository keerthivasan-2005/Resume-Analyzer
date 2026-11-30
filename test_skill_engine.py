import sys
from skill_engine import extract_skills, get_available_skills


def test_skill_extraction():
    print("=== STARTING SKILL EXTRACTION ENGINE TESTS ===")

    # Test 1: Standard resume text with multiple target skills
    sample_resume_text = """
    John Doe - Senior Software Engineer
    Summary:
    Experienced developer proficient in Java, Python, JavaScript, and React.
    Extensive experience building microservices with Spring Boot and REST API endpoints.
    Proficient with databases including MySQL and PostgreSQL.
    DevOps & Cloud experience: Docker, Git, GitHub, and AWS deployment.
    Web technologies: HTML5, CSS3, Node.js.
    """

    skills = extract_skills(sample_resume_text)
    print(f"\nExtracted Skills ({len(skills)} found):")
    print(skills)

    expected_skills = [
        "AWS", "CSS", "Docker", "Git", "GitHub", "HTML", "Java", "JavaScript",
        "Microservices", "MySQL", "Node.js", "PostgreSQL", "Python", "React",
        "REST API", "Spring Boot"
    ]

    for expected in expected_skills:
        assert expected in skills, f"[FAIL] Expected skill '{expected}' not found in extracted output!"
    print("[PASS] Standard resume skills extraction passed")

    # Test 2: Edge Case — False Substring Prevention ("JavaScript" must NOT match "Java")
    js_only_text = "I have 5 years of experience in JavaScript development."
    js_skills = extract_skills(js_only_text)
    assert "JavaScript" in js_skills, "[FAIL] JavaScript should be extracted"
    assert "Java" not in js_skills, "[FAIL] False positive: Java was extracted from JavaScript text!"
    print("[PASS] False substring match prevention test passed ('JavaScript' vs 'Java')")

    # Test 3: Edge Case — False Substring Prevention ("CSS" must NOT match "C")
    css_only_text = "Expert in CSS and HTML layout design."
    css_skills = extract_skills(css_only_text)
    assert "CSS" in css_skills, "[FAIL] CSS should be extracted"
    assert "C" not in css_skills, "[FAIL] False positive: C was extracted from CSS text!"
    print("[PASS] False substring match prevention test passed ('CSS' vs 'C')")

    # Test 4: Edge Case — False Substring Prevention ("Springtime" must NOT match "Spring")
    unrelated_word_text = "I enjoy working in the springtime weather."
    unrelated_skills = extract_skills(unrelated_word_text)
    assert "Spring" not in unrelated_skills, "[FAIL] False positive: Spring was extracted from 'springtime'!"
    print("[PASS] False substring match prevention test passed ('springtime' vs 'Spring')")

    # Test 5: Case-insensitive matching
    casing_text = "pYtHoN, jAvAsCrIpT, rEaCt, mYsQl, aWs, dOcKeR"
    casing_skills = extract_skills(casing_text)
    assert "Python" in casing_skills
    assert "JavaScript" in casing_skills
    assert "React" in casing_skills
    assert "MySQL" in casing_skills
    assert "AWS" in casing_skills
    assert "Docker" in casing_skills
    print("[PASS] Case-insensitive extraction test passed")

    # Test 6: Empty text & zero skills handling
    empty_skills = extract_skills("")
    assert empty_skills == [], "[FAIL] Empty string should return empty list"

    no_skill_text = "This is a document about managing office supplies and team schedules."
    zero_skills = extract_skills(no_skill_text)
    assert zero_skills == [], "[FAIL] Text with no technical skills should return empty list"
    print("[PASS] Empty and zero skill text handling passed")

    # Test 7: Centralized skills registry check
    available = get_available_skills()
    assert len(available) >= 40, "[FAIL] Master skill dictionary should contain at least 40 skills"
    print(f"[PASS] Master skill registry loaded {len(available)} available skills")

    print("\nALL SKILL EXTRACTION ENGINE TESTS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    test_skill_extraction()

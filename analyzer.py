import PyPDF2

# Open the PDF
pdf_file = open("resumes/sample_resume.pdf", "rb")
reader = PyPDF2.PdfReader(pdf_file)

resume_text = ""

# Read all pages
for page in reader.pages:
    resume_text += page.extract_text()

pdf_file.close()

# Read skills from skills.txt
with open("skills.txt", "r") as file:
    skills = file.read().splitlines()

found_skills = []
missing_skills = []

# Check skills
for skill in skills:
    if skill.lower() in resume_text.lower():
        found_skills.append(skill)
    else:
        missing_skills.append(skill)

total_skills = len(skills)
found_count = len(found_skills)

score = (found_count / total_skills) * 100
print("\n========== RESUME ANALYZER ==========\n")

print("Skills Found")
print("-" * 30)
for skill in found_skills:
    print("✅", skill)

print("\nMissing Skills")
print("-" * 30)
for skill in missing_skills:
    print("❌", skill)

print("\nResume Score")
print("-" * 30)
print(f"{score:.2f}/100")

if score >= 80:
    print("Excellent ⭐⭐⭐⭐⭐")
elif score >= 60:
    print("Good ⭐⭐⭐⭐")
elif score >= 40:
    print("Average ⭐⭐⭐")
else:
    print("Needs Improvement ⭐⭐")
    print("\nSuggestions")
print("-" * 30)

for skill in missing_skills:
    print(f"✔ Learn {skill}")
from typing import List, Dict, Any

# Centralized Map of Skill Recommendations
SKILL_RECOMMENDATIONS_MAP: Dict[str, Dict[str, Any]] = {
    "JavaScript": {
        "reason": "Essential programming language for client-side web interactivity and full-stack development.",
        "recommended_topics": ["ES6+ Modern Syntax", "Async/Await & Promises", "DOM Manipulation", "Event Loop & Closures"]
    },
    "React": {
        "reason": "Leading frontend UI library required for modern component-based web interfaces.",
        "recommended_topics": ["React Components & Props", "Hooks (useState, useEffect)", "Context API & State Management", "API Integration & Fetching"]
    },
    "Node.js": {
        "reason": "Server-side JavaScript environment for building scalable backend services.",
        "recommended_topics": ["Express.js Framework", "Event Loop & Non-blocking I/O", "REST API Development", "Node Package Manager (NPM)"]
    },
    "Python": {
        "reason": "Core programming language for backend engineering, AI/ML, and data analysis.",
        "recommended_topics": ["Python Data Structures", "Object-Oriented Programming (OOP)", "Virtual Environments", "FastAPI / Django Frameworks"]
    },
    "Java": {
        "reason": "Enterprise backend programming language widely used in scalable microservices.",
        "recommended_topics": ["Core Java Syntax & OOP", "Java Collections Framework", "Multithreading & Concurrency", "JVM Memory & Performance"]
    },
    "Spring Boot": {
        "reason": "Enterprise Java framework for building production-grade REST APIs and microservices.",
        "recommended_topics": ["Spring REST Controllers & Services", "Spring Data JPA & Hibernate", "Dependency Injection", "Spring Security Authentication"]
    },
    "SQL": {
        "reason": "Standard language for managing and querying relational database systems.",
        "recommended_topics": ["Complex JOINs & Subqueries", "GROUP BY & Aggregate Functions", "Database Indexing & Performance", "ACID Transactions"]
    },
    "MySQL": {
        "reason": "Popular open-source relational database management system.",
        "recommended_topics": ["Relational Schema Design", "Foreign Keys & Constraints", "Query Optimization", "MySQL Workbench Usage"]
    },
    "PostgreSQL": {
        "reason": "Advanced open-source object-relational database system.",
        "recommended_topics": ["Postgres Indexing Strategies", "JSONB Data Types", "Transactions & Locking", "pgAdmin Management"]
    },
    "MongoDB": {
        "reason": "Popular NoSQL document database for un-structured data.",
        "recommended_topics": ["Document Modeling & BSON", "CRUD Operations", "Aggregation Pipeline", "Mongoose ODM Integration"]
    },
    "Docker": {
        "reason": "Containerization platform for consistent application development and deployment.",
        "recommended_topics": ["Dockerfile Creation", "Container Lifecycle Commands", "Docker Compose Multi-Container", "Image Optimization"]
    },
    "Git": {
        "reason": "Distributed version control system essential for collaborative code development.",
        "recommended_topics": ["Git Branching & Merging", "Resolving Merge Conflicts", "Git Rebase & Stash", "Pull Request Workflows"]
    },
    "AWS": {
        "reason": "Industry-leading cloud computing platform.",
        "recommended_topics": ["EC2 Virtual Machines & S3 Storage", "IAM Roles & Security", "AWS Lambda Serverless", "CloudWatch Monitoring"]
    },
    "REST API": {
        "reason": "Standard architectural pattern for client-server communication.",
        "recommended_topics": ["HTTP Request Methods & Status Codes", "JSON Payload Design", "API Authentication (JWT/OAuth)", "OpenAPI/Swagger Specs"]
    },
    "HTML": {
        "reason": "Standard markup language for web page document structure.",
        "recommended_topics": ["Semantic HTML5 Tags", "Form Validation Attributes", "Accessibility (ARIA)", "DOM Tree Structure"]
    },
    "CSS": {
        "reason": "Styling language for creating responsive, visually appealing web interfaces.",
        "recommended_topics": ["Flexbox & CSS Grid Layouts", "Responsive Media Queries", "CSS Variables", "Transitions & Keyframe Animations"]
    },
    "TypeScript": {
        "reason": "Typed superset of JavaScript for building robust, type-safe web applications.",
        "recommended_topics": ["Interfaces & Type Aliases", "Generics & Utility Types", "Strict Null Checks", "TypeScript Compiler Options"]
    },
    "Machine Learning": {
        "reason": "Core artificial intelligence discipline for building data-driven predictive models.",
        "recommended_topics": ["Supervised vs Unsupervised Learning", "Feature Selection & Engineering", "Model Evaluation Metrics (Precision/Recall)", "Scikit-Learn Library"]
    },
    "Deep Learning": {
        "reason": "Advanced neural network architectures for complex AI tasks.",
        "recommended_topics": ["Artificial Neural Networks (ANN)", "Convolutional & Recurrent Networks (CNN/RNN)", "PyTorch & TensorFlow Frameworks", "Hyperparameter Tuning"]
    },
    "Data Analysis": {
        "reason": "Process of inspecting, cleaning, and modeling data to discover useful insights.",
        "recommended_topics": ["Exploratory Data Analysis (EDA)", "Data Cleaning & Preprocessing", "Statistical Metrics", "Data Visualization Techniques"]
    },
    "Pandas": {
        "reason": "Primary Python data manipulation library for structured tabular data.",
        "recommended_topics": ["DataFrame & Series Manipulation", "Data Grouping & Aggregation", "Handling Missing Data (NaN)", "CSV/Excel File I/O"]
    },
    "Power BI": {
        "reason": "Business intelligence tool for building interactive reports and executive dashboards.",
        "recommended_topics": ["DAX Measures & Calculated Columns", "Data Modeling & Relationships", "Power Query Transformation", "Dashboard Layouts"]
    }
}


def generate_recommendations(
    missing_required_skills: List[str],
    missing_optional_skills: List[str] = []
) -> List[Dict[str, Any]]:
    """
    Generates structured, actionable learning recommendations for missing skills.
    Only recommends skills that are actually missing (candidate does not possess them).
    Required missing skills get 'High' priority; optional missing skills get 'Medium'.
    """
    recommendations = []

    # Process missing required skills (High Priority)
    for skill in missing_required_skills:
        info = SKILL_RECOMMENDATIONS_MAP.get(skill, {
            "reason": f"Core required skill for the target job role.",
            "recommended_topics": [f"{skill} Core Concepts", f"{skill} Best Practices", "Hands-on Portfolio Project"]
        })
        recommendations.append({
            "skill": skill,
            "priority": "High",
            "reason": info["reason"],
            "recommended_topics": info["recommended_topics"]
        })

    # Process missing optional skills (Medium Priority)
    for skill in missing_optional_skills:
        info = SKILL_RECOMMENDATIONS_MAP.get(skill, {
            "reason": f"Valuable optional skill that enhances competitiveness for this role.",
            "recommended_topics": [f"{skill} Overview", f"{skill} Integration", "Basic Usage"]
        })
        recommendations.append({
            "skill": skill,
            "priority": "Medium",
            "reason": info["reason"],
            "recommended_topics": info["recommended_topics"]
        })

    return recommendations

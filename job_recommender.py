
from urllib.parse import quote_plus


def recommend_jobs(company_name, job_title="Internship"):
    """
    Generate a company-specific careers search link.
    This provides a search link, not verified live job vacancies.
    """

    if not company_name or company_name == "Not detected":
        return {
            "status": "Company not identified",
            "message": "Enter a company name to find relevant career opportunities.",
            "jobs": []
        }

    company = company_name.strip()
    title = job_title.strip() or "Internship"

    search_query = quote_plus(f"{company} {title} careers")
    search_url = (
        "https://www.google.com/search?q="
        + search_query
    )

    return {
        "status": "Recommendation links generated",
        "company": company,
        "job_title": title,
        "jobs": [
            {
                "title": f"{title} opportunities at {company}",
                "company": company,
                "apply_url": search_url,
                "source": "Company careers search"
            }
        ]
    }

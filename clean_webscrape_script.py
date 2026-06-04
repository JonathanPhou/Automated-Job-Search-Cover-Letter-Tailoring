from webscrape_function import *
import json
import time

def run_webscrape_tailor_pipeline(url, header, skills, project_data, project_priori, cover_letter_temp):
    tailored_job = []
    seen_jobIds = []
    page = 1
    while True:
        if page != 1:
            url = url + f"?page={page}&"

        data = scrape_seek_html(url, header)
        results = data["results"]
        # If empty page (no more results then ignore and exit while true loop)
        if not results['jobIds']:
            break
        current_jobs = []
        # Iterate through every job in that page to run pipeline:
        for jobId in list(results['jobIds']):
            # Skip job if already in job listing
            if jobId in seen_jobIds:
                continue

            graphql_url = "https://nz.seek.com/graphql"
            # Run post request using a graphql query to get the title and content
            full_job_details = get_job_data(graphql_url, jobId)
            job_attributes = full_job_details['data']['jobDetails']['job']
            company_name = job_attributes['advertiser']['name']
            job_title = job_attributes['title']

            # Run a boolean job screening to check if the job is relevant based on its title
            boolean_screening_result = boolean_job_screening(job_title)
            if not boolean_screening_result:
                continue
            # Format the job description -> remove html tags while keeping consistent flow
            job_description = format_job_description(job_attributes['content2'])

            # If job title is relevant, check with AI:
            ai_screening_result = llm_job_screening(job_description)

            if isinstance(ai_screening_result, bool):
                continue

            ## Save one specific job details to test LLM
            # json_info = {"jobId": jobId, "company_name": company_name, "job_title": job_title, "job_description": str(ai_screening_result)}
            # with open("relevant_job_attributes.txt", "w", encoding="utf-8") as f:
            #     json.dump(json_info, f)

            # Tailor a cover letter based on the job description
            tailored_cover_letter = llm_cv_tailoring(company_name, job_title, str(ai_screening_result), skills, project_data, project_priori, cover_letter_temp)
            tailored_job.append({"job_url": url + f"jobId={jobId}", "job_title": job_title, "tailored_cover_letter": tailored_cover_letter})

        page += 1

    return tailored_job

if __name__ == "__main__":
    start = time.time()
    url = "https://nz.seek.com/data-science-jobs/in-All-Australia?"

    header = {
        "User-Agent": "Mozilla/5.0"
    }
    with open("Skills.txt", mode="r", encoding='utf-8') as f:
        skills = f.read()

    with open("Project Data.txt", mode="r", encoding='utf-8') as f:
        project_data = f.read()

    with open("Project Prioritisation.txt", mode="r", encoding='utf-8') as f:
        project_priori = f.read()

    with open("Cover Letter Template.txt", mode="r", encoding='utf-8') as f:
        cover_letter_temp = f.read()

    tailored_jobs = run_webscrape_tailor_pipeline(url, header, skills, project_data, project_priori, cover_letter_temp)

    end = time.time()
    with open("data.json", "w") as f:
        json.dump(tailored_jobs, f)
    print(f"Total time elapsed:{end - start}")

    # For testing:
    # with open("relevant_job_attributes.txt", "r") as f:
    #     job_info = json.load(f)
    #
    # llm_cv_tailoring(job_info["company_name"], job_info["job_title"], job_info["job_description"], skills, project_data, project_priori, cover_letter_temp)

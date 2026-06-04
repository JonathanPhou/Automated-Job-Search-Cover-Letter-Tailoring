from bs4 import BeautifulSoup
import requests
import re
import json
url = "https://nz.seek.com/data-science-jobs/in-All-Australia"

headers = {
    "User-Agent": "Mozilla/5.0"
}

# response = requests.get(url)
# html = response.text
# soup = BeautifulSoup(html, "html.parser")
# with open("seek_data_science_australia.html", "w", encoding="utf-8") as f:
#     f.write(response.text)
with open("seek_data_science_australia.html", "r", encoding="utf-8") as f:
    soup = BeautifulSoup(f, "html.parser")

# There is no jobCard attribute representing a container to seperate each job (returns [])
# job_cards = soup.find_all('article', {'data-automation': 'jobCard'})
# print("data-automation" in response.text)

# Note: There is useful tags in the data-automation tag such as :jobTitle, jobComopany, jobSalary, jobLocation,
# jobShortDescription however, they may not be index matched i.e., the first element in each attribute may not
# represent the same job
# job_cards = soup.find_all(attrs={"data-automation": True})
# data_automation_attribute = []
# for tag in job_cards:
#     data_automation_attribute.append(tag.get("data-automation"))
#
# print("job" in data_automation_attribute)

# We somehow found that in the html, (using DevTools), there's a tag: script data-automation="server-state" that runs
# a script and contains JSON objects of all jobs. As such, instead of HTML parsing/scraping, we use bs4 to locate and
# retrieve this container and the JSON objects inside of it

script = soup.find("script", {"data-automation": "server-state"})
# Regex search for "window.SEEK_REDUX_DATA = {}" (javascript object). \s means whitespace, * means 0 or more and .
# means any character (wildcard expressions in regex) and () means only that object so extract only the dictionary
# (exclude window.SEEK_REDUX_DATA =), and ; is to represent the ending of a javascript object.
# re.DOTALL means the wildcard "." now includes newlines (doesn't originally so hello \n world would break)
match = re.search(r'window\.SEEK_REDUX_DATA\s*=\s*(.*?);', script.get_text(), re.DOTALL)
if match:
    data_str = match.group(1)

data = json.loads(data_str)
# print(type(data["results"]["results"]["jobs"]))
# print(data["results"]["results"]["jobs"][0].keys())

# Print test for a singular job (check its keys and specific value for important attributes such as title, teaser, etc
jobs = data["results"]["results"]["jobs"]
job_zero = jobs[0]
print(job_zero.keys())
# print(job.keys())
# print(job["title"])
# print(job["companyName"])
# print(job["teaser"])
# print(" ".join(job["bulletPoints"]))
# print(job["locations"][0]["label"])
# print(job["salaryLabel"])


# Note: Unable to find the full job description of the specific job using its job id and going to the correct url.
# (It has something to do with the fact that requests only gives the raw shell html (not the fetched GraphQL object +
# dynamic JS rendering that contains the whole job description - that container takes longer to load as well)

# Test getting the job id of a specific job to redirect to the jobs listing page that has the actual description
job_id = jobs[0]["id"]
# upd_url = url + f"?jobId={job_id}"
# job_id_resp = requests.get(upd_url)
# Manually save the first jobs html page (see if I can get the description from the local page before itering through
# all pages)
# with open("seek_data_science_australia_jobId=91861363.html", "w", encoding="utf-8") as f:
#     f.write(job_id_resp.text)
# Inspect the html to see if I can find the full job description of this single job
# with open("seek_data_science_australia_jobId=91861363.html", "r", encoding="utf-8") as f:
#     soup = BeautifulSoup(f, "html.parser")
# script = soup.find("script", {"data-automation": "server-state"})
graph_ql_url = "https://nz.seek.com/graphql"
query = """ 
query getJob($jobId: ID!, $zone: Zone!) {
    jobDetails(id: $jobId) {
        job {
            title
            content2(zone: $zone)
        }
    }
}
"""

variables = {"jobId" : str(job_id), "zone" : "anz-2"}
payload = {"query": query, "variables": variables}
response_data = requests.post(graph_ql_url, json=payload)
full_job_data = response_data.json()
print(full_job_data)
html = BeautifulSoup(full_job_data["data"]["jobDetails"]["job"]["content2"], 'html.parser')
for tag in html.find_all(["strong", "b", "em", "i", "u"]):
    tag.unwrap()

print(html)
lines = []
for el in html.find_all(["h1", "h2", "h3", "h4", "p", "li"]):
    text = el.get_text(" ", strip=True)
    if el.name == "p" and el.find_parent("li"):
        continue
    if el:
        lines.append(text)

cleaned_description = "\n".join(lines)
print(cleaned_description)
print("\n============================BREAK=====================================\n")
# When debugging, even after removing the "strong" tag using tag.unwrap(). the text is still separated "\n"
# all_p = html.find_all("p")
# for p in all_p:
#     for child in p.children:
#         print(repr(child))


job_list_candidates = []

# As using llm to check every job descriptions takes a lot of time and tokens and using just keywords as filters to
# exclude jobs may lead to some relevant jobs being discarded/or keeping irrelevant ones (e.g., excluding any jobs
# with the keyword senior may exclude a job that is meant for a junior role but mentions "guidance under senior DS etc")
# Thus, we combine both. Filter ONLY on the title of the job as those are explicit and hard to get any type errors and
# from the jobs that pass this screening, use a LLM to process them.

irrelevant_keywords = ["senior", "principal", "manager", "lead", "director", "head of"]
relevant_keywords = ["data science", "data scientist", "ml engineer", "machine learning", "ai engineer", "artificial intelligence", "analytics", "computer vision"]

if job_zero.title in relevant_keywords and job_zero.title not in irrelevant_keywords:
    job_zero.append(job_list_candidates)





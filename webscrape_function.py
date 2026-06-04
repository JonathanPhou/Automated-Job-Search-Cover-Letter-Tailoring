from bs4 import BeautifulSoup
import requests
import re
import json
import os

from pydantic import BaseModel
from langchain_huggingface import HuggingFaceEndpoint, ChatHuggingFace
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.messages import SystemMessage, HumanMessage

def scrape_seek_html(url, header):
    response = requests.get(url, header)
    html = response.text
    soup = BeautifulSoup(html, "html.parser")


    # NOTE: This is to save and then open the html (for testing, to prevent repeated calls to the site)
    # with open("seek_data_science_australia.html", "w", encoding="utf-8") as f:
    #     f.write(response.text)

    # with open("seek_data_science_australia.html", "r", encoding="utf-8") as f:
    #     soup = BeautifulSoup(f, "html.parser")

    script = soup.find("script", {"data-automation": "server-state"})
    match = re.search(r'window\.SEEK_REDUX_DATA\s*=\s*(.*?);', script.get_text(), re.DOTALL)
    data_str = match.group(1)

    return json.loads(data_str)


def get_job_data(url, jobId):
    graph_ql_url = url
    # GraphQL query used to retrieve job details from SEEK's API
    query = """ 
    query getJob($jobId: ID!, $zone: Zone!) {
        jobDetails(id: $jobId) {
            job {
                title
                content2(zone: $zone)
                advertiser {
                    name
                }
            }
        }
    }
    """

    variables = {"jobId": str(jobId), "zone": "anz-2"}
    payload = {"query": query, "variables": variables}
    response_data = requests.post(graph_ql_url, json=payload)
    full_job_data = response_data.json()

    return full_job_data


def format_job_description(job_desc):
    html = BeautifulSoup(job_desc, 'html.parser')
    # Unwrap all formatting tags
    for tag in html.find_all(["strong", "b", "em", "i", "u"]):
        tag.unwrap()

    lines = []
    # Iterate through all header/paragraph tags
    for element in html.find_all(["h1", "h2", "h3", "h4", "p", "li"]):
        text = element.get_text(" ", strip=True)
        # Account for bullet point sentences (with both a p and a li tag) to prevent repeats of the same sentence
        if element.name == "p" and element.find_parent("li"):
            continue
        if element:
            lines.append(text)

    return lines


def boolean_job_screening(job_title):
    irrelevant_keywords = ["senior", "principal", "manager", "lead", "director", "head of"]
    relevant_keywords = ["data science", "data scientist", "ml engineer", "ml modeller", "machine learning", "ai engineer",
                         "artificial intelligence", "analytics", "computer vision"]

    job_title = job_title.lower()

    # Check each irrelevant/relevant keywords to see if they're in the title string or not
    has_irrelevant = any(keyword in job_title for keyword in irrelevant_keywords)
    has_relevant = any(keyword in job_title for keyword in relevant_keywords)

    # Ensure the title contains no irrelevant keywords and at least one relevant keyword
    if not has_irrelevant and has_relevant:
        return True

    return False


def llm_job_screening(job_description):
    # Use the OS to fetch my stored API key instead of manually typing it for safety
    api_token = os.getenv("HF_API_KEY")
    # Specify the model, api token and task for the LLM
    endpoint = HuggingFaceEndpoint(
        repo_id="Qwen/Qwen2.5-7B-Instruct", huggingfacehub_api_token=api_token, task="conversational")

    llm = ChatHuggingFace(llm=endpoint)

    system_prompt = """
    You are an expert recruiter and career assistant
    specialized in a Junior/Mid Artificial Intelligence (AI), Machine Learning,
    and Data Science roles. Pay close attention to the number of years (should be relatively low)
    """

    # Create a Pydantic BaseModel object that uses type annotation to ensure that the model responds in a specific way
    # (in this case, our model will return a boolean value based on the task defined in the system prompt)
    class JobScreen(BaseModel):
        response: bool

    # Create a parser which validates the llms output in terms of whether it follows the schema defined
    parser = PydanticOutputParser(pydantic_object=JobScreen)
    format_instructions = parser.get_format_instructions()
    # Create a template used to define the llms behaviour and the user prompt
    prompt = ChatPromptTemplate.from_messages([("system", system_prompt + "\n\n{format_instructions}"), ("human", "{job_description}")])

    chain = prompt | llm | parser

    # Run the chain that creates the prompt using the template defined and the input data, runs the llm given the
    # prompt, and return a Pydantic object after validating that the llms response follows the schema
    result = chain.invoke({"format_instructions": format_instructions, "job_description": job_description})

    # NOTE: THE way I did it was manual as .with_structured_output is not supported by HuggingFace (this is the
    # abstraction way of doing it)
    # structured_llm = llm.with_structured_output(JobScreen)
    # structured_llm.invoke([SystemMessage(system_prompt), HumanMessage(user_prompt)])

    # Return false if job description is not valid
    if not result:
        return result

    # If valid, summarise the job description so the LLM for tailoring doesn't have redundant information
    class JobSummary(BaseModel):
        key_skills: list[str]
        technical_focus: list[str]
        desired_traits: list[str]
        domain_focus: list[str]

    # Use the same chain but just adjust the system prompt and parser
    system_prompt = """
    Summarise this job description. Return concise keywords only.
    
    Rules:
    - key_skills: 3-8 short technical skills 
    - technical_focus: 2-6 short technical objectives
    - desired_traits: 3-8 short personality traits
    - domain_focus: 2-6 short industry/business domains.
    
    Do not copy full sentences from the job description.
    Do not include benefits, or company perks.
    Do not include any VISA requirements (only do if the job is only for Australian's (No New Zealanders).
    Use short phrases of 1-4 words where possible.
    
    Examples:
    key_skills:
    ["Python", "Data Analysis", "Machine Learning", "RAG"]
    technical_focus:
    ["Market Analysis", "Workflow Automation", "AI Application Development"]
    desired_traits:
    ["Curiosity", "Teamwork", "Initiative"]
    domain_focus:
    ["Manufacturing", "Supply Chain", "Quality Control"]
    """

    prompt = ChatPromptTemplate.from_messages(
        [("system", system_prompt + "\n\n{format_instructions}"), ("human", "{job_description}")])

    parser = PydanticOutputParser(pydantic_object=JobSummary)
    format_instructions = parser.get_format_instructions()
    chain = prompt | llm | parser
    summarised_job_desc = chain.invoke({"format_instructions": format_instructions, "job_description": job_description})

    return summarised_job_desc


def llm_project_selection(project_data, project_priori, job_title):

    api_token = os.getenv("HF_API_KEY")
    endpoint = HuggingFaceEndpoint(repo_id="Qwen/Qwen2.5-7B-Instruct", huggingfacehub_api_token=api_token,
                                   task="conversational", max_new_tokens=1000)
    llm = ChatHuggingFace(llm=endpoint)

    system_prompt = """
You are an expert project selector.

Use the Prioritisation Schema to determine which projects should be selected that is best relevant for the job role.

The Prioritisation Schema already defines the recommended project combinations for each type of role.

Return exactly two project numbers.

Important:
- The first project must be more relevant than the second.
     """

    # Return a list on integers referring to the project's number
    class ProjectSelection(BaseModel):
        projects: list[int]

    parser = PydanticOutputParser(pydantic_object=ProjectSelection)
    format_instructions = parser.get_format_instructions()
    # Add the job title and project data as user input
    prompt = ChatPromptTemplate.from_messages(
        [("system", system_prompt + "\n\n{format_instructions}"),
         ("human", "JOB ROLE:\n{job_title}\nPRIORITISATION SCHEMA:\n{project_priori}\nPROJECT LIST:\n{project_data}")])

    chain = prompt | llm | parser

    numbered_project_list = chain.invoke({"format_instructions": format_instructions, "job_title": job_title,
                                          "project_priori": project_priori, "project_data": project_data})

    return numbered_project_list.projects


def format_project_data(project_data):
    project_dict = {}
    # Match on the project number + . e.g. 1. or 2. where () is a capturing group i.e., keeps the 1. (normally removed
    # since 1. is the delimiter)
    splitted_data = re.split(r"(\d+\.)", project_data)

    # Convert the list into a dictionary by indexing
    for i in range(1, len(splitted_data), 2):
        project_index = int(splitted_data[i].rstrip("."))
        project_dict[project_index] = splitted_data[i + 1]

    return project_dict
def llm_cv_tailoring(company_name, job_title, job_description, skills, project_data, project_priori, cover_letter_temp):
    # Add a new line after each attribute instead of a space

    job_description = job_description.replace("] ", "]\n")
    # Before tailoring, add a step to select which projects are relevant to the actual job (minimise the amount
    # of noise in the prompt)
    numbered_project_list = llm_project_selection(project_data, project_priori, job_title)
    project_dict = format_project_data(project_data)

    selected_project_info = ""
    # Combine the information for all selected projects
    for i, project_index in enumerate(numbered_project_list):
        selected_project_info = selected_project_info + f"Project{i+1}: " + project_dict[project_index]

    api_token = os.getenv("HF_API_KEY")
    endpoint = HuggingFaceEndpoint(repo_id="Qwen/Qwen2.5-7B-Instruct", huggingfacehub_api_token=api_token, task="text-generation", max_new_tokens=1000, temperature=0)
    llm = ChatHuggingFace(llm=endpoint)

    system_prompt = """
You are an expert cover letter writer.
Cover letter will most likely link to a Junior/Mid Artificial Intelligence (AI), Machine Learning,
or Data Analyst/Scientist role.

Follow all formatting requirements exactly.

If the user specifies exactly 4 paragraphs,
you must generate exactly 4 paragraphs.

If the user specifies a project for a paragraph,
do not discuss any other project in that paragraph.
"""


    user_prompt = f"""
ROLE:\n{job_title}\n
COMPANY:\n{company_name}\n
JOB SUMMARY:\n{job_description}\n
CANDIDATE SKILLS:\n{skills}\n
SELECTED PROJECTS:\n{selected_project_info}\n
INSTRUCTIONS:\n{cover_letter_temp}
"""

    result = llm.invoke([SystemMessage(system_prompt), HumanMessage(user_prompt)])
    tailored_cv = result.content
    return tailored_cv


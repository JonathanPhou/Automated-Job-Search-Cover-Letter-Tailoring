# Automated Job Search & Cover Letter Tailoring

An AI-assisted job search workflow that screens SEEK listings for relevant opportunities and generates tailored cover letters based on job requirements.

## Features

- Scrapes SEEK job listings
- Extracts full job descriptions through SEEK's GraphQL API
- Filters jobs using keyword and LLM-based screening
- Generates tailored cover letters using LangChain and Hugging Face models

## Tech Stack

- Python
- BeautifulSoup
- Requests
- GraphQL
- LangChain
- Hugging Face
- Pydantic

## Workflow

```text
SEEK Listings
      ↓
 Web Scraping
      ↓
 GraphQL Query
      ↓
 Job Screening
      ↓
 Cover Letter Generation
```

## Future Improvements

- RAG-based project selection
- CV tailoring
- Application tracking dashboard
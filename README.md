# Autonomous AI Research Agent

An AI-powered research automation system built entirely with **n8n**, designed to collect information from multiple sources, process research data, and generate structured AI-powered insights through automated workflows.

> Turning research queries into structured intelligence through workflow automation and AI agents.

## Overview

The Autonomous AI Research Agent is an experimental AI automation project that explores how workflow orchestration and Large Language Models (LLMs) can work together to automate research tasks.

Instead of manually searching multiple sources and organizing information, the system uses n8n workflows to coordinate API requests, process information, and leverage AI models for intelligent analysis.

The project is being developed incrementally, with an emphasis on workflow reliability, modularity, and practical AI integration.

## Architecture

```mermaid
                 Research Query
                       |
                       v
                 Manual Trigger
                       |
                       v
                   Edit Fields
                       |
                       v
                 JavaScript Code
                       |
                       v
                  HTTP Request
                       |
                       v
                Conditional Routing
                       |
              +--------+--------+
              |                 |
              v                 v
          Data Branch       Research Branch
              |                 |
           Split Out        Hacker News API
              |                 |
           Aggregate       Data Processing
              |                 |
              +--------+--------+
                       |
                       v
                 AI Processing
                       |
                       v
                Structured Output
                       |
                       v
                  AI Agent
                       |
                 Tool Calling
                       |
                       v
                Final AI Output
```

## Tech Stack

| Technology | Purpose |
|---|---|
| n8n | Workflow orchestration |
| JavaScript | Data transformation |
| Groq | LLM integration |
| AI Agent | AI-powered task execution |
| Structured Output Parser | Structured AI responses |
| Hacker News API | Research data collection |
| HTTP Request | External API integration |
| Simple Memory | Conversational context |

## Current Features

- [x] Automated workflow execution
- [x] Structured input handling
- [x] JavaScript-based data transformation
- [x] HTTP API integration
- [x] Conditional workflow branching
- [x] Data splitting and aggregation
- [x] Groq LLM integration
- [x] AI Agent integration
- [x] Structured Output Parser
- [x] Simple Memory integration
- [x] Hacker News API integration

## Workflow Components

### 1. Input Processing
Accepts research-related inputs and prepares structured data for downstream processing.

### 2. API Integration
Uses HTTP Request nodes to retrieve external information, including Hacker News data.

### 3. Data Processing
Uses JavaScript, Split Out, Aggregate, IF, Switch, and Merge nodes to transform and route information.

### 4. AI Processing
Integrates Groq-powered language models and Basic LLM Chain nodes to process research information.

### 5. AI Agent
Uses an AI Agent node with connected tools and memory to support tool-based AI workflows.

### 6. Structured Output
Uses a Structured Output Parser to produce predictable, structured AI responses.

## Repository Structure

```text
autonomous-ai-research-agent/
│
├── workflows/
│   └── research-agent.json
│
├── screenshots/
│   └── workflow-architecture.png
│
├── documentation/
│   ├── architecture.md
│   └── setup-guide.md
│
├── examples/
│   └── sample-output.json
│
├── README.md
└── .gitignore
```

## Getting Started

### Prerequisites

- n8n instance (cloud or self-hosted)
- Groq API key
- Basic understanding of APIs and JSON
- Git

### Installation

1. Clone the repository:

```bash
git clone https://github.com/YOUR_USERNAME/autonomous-ai-research-agent.git
```

2. Open your n8n instance.

3. Import the workflow JSON file from the `workflows/` directory.

4. Configure the required credentials in n8n.

5. Review the node configurations and API parameters.

6. Execute the workflow and inspect the execution output.

**Important:** API credentials are not included in this repository. Configure your own credentials securely inside n8n.

## Future Improvements

- [ ] Multi-source research collection
- [ ] Automated source extraction and summarization
- [ ] Research source verification
- [ ] Citation-based report generation
- [ ] Advanced RAG integration
- [ ] Vector database integration
- [ ] Human-in-the-loop approval
- [ ] Workflow error handling and retry mechanisms
- [ ] Research history and persistent storage
- [ ] Execution monitoring and cost tracking

## Learning Objectives

This project is also a practical learning journey focused on:

- Workflow automation
- AI Agent orchestration
- LLM integration
- API communication
- JSON data processing
- Tool calling
- Structured AI outputs
- Reliable AI workflow design

## Project Status

**Status:** In Development

This project is actively evolving. New capabilities, workflow improvements, and documentation will be added as development progresses.

## Author

**Shivam Patra**

- GitHub: [@shivampatra2027](https://github.com/shivampatra2027)
- LinkedIn: [shivampatra49](https://www.linkedin.com/in/shivampatra49/)

---

*Built with curiosity, automation, and the belief that What if it works?* 

<img width="1479" height="337" alt="image" src="https://github.com/user-attachments/assets/af8b6bd4-207b-4161-aaa5-aa2d8f0fd5a3" />


If you find this project interesting, consider giving the repository a star!

# Routing Planner AI: Malaysia Multi-Agent Public Transport Route Planning System
> IBIC 2027: Citizens First (GovTech & Digital Public Services)

> Contributors: Kenzie Nathan Ng, Reinaldo Benedict Halim, Robin Cahyadi, Vincent Octacolin

## Overview
Routing Planner AI is an agentic AI designed for Malaysia's government to support public transport route planning and optimization, such as:

1. Identifying underserved areas with limited public transportation access.
2. Locating where transport demand is the highest.
3. Determining whether new routes or adjustments are needed.
4. Generating optimal public transport routing solutions.

The Routing Planner AI does not simply generate answers for the user, it executes the command in a multi-staged operations by:

1. Identifies the real-world public transport gap and accesibility issues.
2. Validates hypotheses using external data and evidences.
3. Selects optimal routing strategies using geospatial analysis.
4. Converts decisions into actionable transport planning insights.
5. Produces map-ready routes for visualization.

Through only these stages, the agentic AI integrates:
1. Iterative LLM Reasoning with Gemini.
2. Evidence-based validation loops.
3. Geospatial Analysis (OSMnx and Open street Map).
4. Multi Agent planning pipeline.
5. 3D Visualization using CesiumJS.

## SDG Alignment
City Planner AI contributes to multiple United Nations Sustainable Development Goals (SDGs), including:
1) SDG 11: Sustainable Cities and Communities
- Improving public transport accessibility and reducing urban mobility gaps.
2) SDG 9: Industry, Innovation and Infrastructure
- Advancing AI-driven transport routing and infrastructure optimization.
3) SDG 13: Climate Action
- Supporting emission reduction and sustainable transport planning through optimized routing.

## The Core Idea
### From AI Answers to AI Decisions
Instead of a single shot generated AI response, Routing Planner AI applies a structured decision-making system:

1. Specialized multi agents with distinct roles. 
2. Iterative validation loops to reject weak reasoning.
3. Geospatial intelligence for public transport routing optimization.
4. Evidence-based decision making using real-world data.

As a result, the Routing Planner AI produces reliable, structured, and explainable routing decisions that help identify underserved areas and improve public transport accessibility.

## System Architecture
<p align="left">
  <img src="Routing_Planner.png" width="400"/>
</p>
<i><b>Routing Planner AI System Architecture</b></i>

## Agentic Workflow
### 1. Input and Initial Discovery
[1] User Input: User selects a Malaysian city or town.

[2] Evidence Understanding Agent: Analyze the problem based on the data retrieved from the database and RAG.

### 2. User Interaction
User selects ONE challenge for the agents to investigate further (e.g., First-Mile Connectivity).

### 3. Gemini Hypothesis Loop 
This is the core reasoning engine, performing up to 3 iterations to find a "routable" problem:

[1] Focused Evidence pack: Retrieve transit assets (bus stops, rail) and land-use density database.

[2] Generate Hypothesis: 'diagnostic_agent' proposes a specific junction or corridor with road aliases.

[3] Score Alignment: Measures how well the spatial deficit supports the challenge.

[4] Route Feasibility: A critical check using OSMnx to ensure the location is graph-routable.

[5] Decision Path: If the location is not routable or lacks evidence, the loop retries (max 3 attempts).

This step ensures the outputs are validated through real evidences.

### 4. Data Selection and Sturcturing
This process selects the best hotspots, by grouping them into:
- PRIMARY_MICRO: Highest graded routable hypothesis.
- SECONDARY_MICRO: Second best  distinct hypothesis.

With a structured output:

    {

        "CHALLENGE": "...",

        "PRIMARY_MICRO": "...",

        "SECONDARY_MICRO": "...",

        "ROUTING_LABELS": "...",

        "CONFIDENCE": "...",

        "EVIDENCE_WINDOW": "..."
    }

### 5. Execution and Visualization Pipeline
When the user selects a micro-level issue, the system executes:

#### [1] Graph Routing (OSMnx)
- Builds the local road network graph.
- Performs connectivity analysis and generates path candidates.

#### [2] Evidence Understanding Agent
- Determines logistical strategy (e.g., Feeder Bus vs. BRT).
- Evaluates road classes and candidate attributes.

#### [3] Solution Agent
- Designs specific infrastructure interventions (e.g., Lane reallocation).
- Converts strategy into a technical, actionable plan (What + Where + How).

#### [4] Building Agent
- Converts the solution into structured map instructions (POINT/POLYLINE/POLYGON).
- Mandatory Simulation: Generates 3D vehicle flow data for the improved corridor.

#### [5] CesiumJS Visualization
- Renders the final 3D environment with interactive infrastructure and traffic simulations.

## System Layers
### [1] LLM Reasoning Layer
- Gemini: The core "brain" for reasoning and decision-making.
- Google ADK: Manages agent orchestration, session memory, and iterative loops.
- Functions: Hypothesis generation, Evidence auditing, and Policy enforcement.

### [2] Agent Workflow Layer
The agents work in a strictly controlled pipeline:

1. Understand: evidence_understanding_agent
2. Diagnostic: diagnostic_agent
3. Solution: solution_strategy_agent
4. Feasibility: feasibility_reviewer_agent
5. Building: building_agent

### [3] Geospatial Data Layer
- OSMnx: For graph-based network analysis and routing.
- Overpass API: For retrieving real-world road geometry and transit assets.
- Nominatim: For geocoding and translating names into spatial coordinates.
- CesiumJS: The 3D engine for geospatial rendering and simulation.

## Example Output
| Component | Result |
| :------ | :------ |
| Challenge | First-Mile Connectivity Gap for B40/M40 Commuters |
| Primary Micro | Taman Maluri MRT Station Accessibility Link |
| Secondary Micro | Jalan Cheras / Jalan Loke Yew Corridor |
| Confidence | 0.85 |
| Evidence Window | OSM Spatial Audit + Verified Transit Complaints |

## Tools Used
These are the tools used within this system:
### [1] Backend
- Python
- Gemini (Google Generative AI)
- APIs: FastAPI, HereAPI
- Retrieval Augmented Generation (RAG)
- Google ADK (Agent Development Kit)

### [2] Frontend
- Node.js / Express
- Firebase
- NetworkX

### [3] Geospatial
- OSMnx
- CesiumJS
- Noninatim

## Installation Steps
    git clone https://github.com/Kenzie-ly/City-Planner.git
    cd city-planner
    pip install -r requirements.txt
    uvicorn app:app --reload

## System Usage
[1] Start the APIs
> uvicorn app:app --reload

[2] Call /api/start

[3] Interact via /api/chat

### <b> Example: </b>

User: 
> Kuala Lumpur
    
System response:

    "Problem_1": First-mile connectivity for workers 
    
    "Problem_2": Industrial freight bottlenecks 
    
    "Problem_3": Bus reliability issues


User:
>Selects "1"

System response:

    Found Validated Hotspots: 
    
    PRIMARY_MICRO: Jalan Hulu Langat Junction 
    
    SECONDARY_MICRO: Taman Midah MRT Access

User: 
>Selects PRIMARY_MICRO

System Response:

    Planning: 
    
    Feeder Bus Route Expansion 
    
    3D Output: 
    
    Map updated with polyline paths, bus-stop points, and vehicle simulations.

## Future Improvements
While the Routing Planner AI prototype demonstrates a functional multi-agent transport routing system, future enhancements will focus on sa real-world deployment platform: 

1) Real-Time Transport Data Integration.
- integration of live traffic and public transport data to enable real-time route optimization and adaptive planning.

2) Machine Learning-Based Demand Prediction
- Use of clustering nad predictive models to identify high-demand areas and forecast future transport needs

3) Enhanced Security with Authentication, Audit Logging, and Role-Based Access Control.
- Implementation of these secure access control system to ensure multiple usage across government departments. 

4) Multi-Modal Transport Optimization
- Support for integrated route planning across MRT, LRT, BRT, KTM, buses, and other transport system. 

5) Comparative analysis of multiple cities for strategic reasoning.
- Enable comparison of transport accessibility and efficiency across cities.

These improvements collectively transforms the Routing Planner AI from a prototype into a secure and data-driven system capable of supporting smarter and more efficient public transport planning.

## Unique Features
Our system introduces several key features that differentiate it from traditional planning tools:
- Multi-agent decision-making pipeline with iterative validation  
- Evidence-based routing suggestions with confidence scoring  
- Identification of underserved areas with limited transport access  
- Interactive chatbot with guided decision flow using selectable cards  
- End-to-end transformation from user input to 3D route visualization  
- Integration of AI reasoning with real-world geospatial data  

These features enable Routing Planner AI to provide structured, explainable, and actionable public transport planning insights.

## Why Routing Planner AI Matters
Malaysia’s public transport planning often relies on manual analysis and fragmented data. This results in underserved areas, inefficient route coverage, and limited accessibility for citizens, especially students and workers.

Routing Planner AI addresses these challenges by introducing an evidence-driven and explainable AI system that identifies transport gaps, prioritizes high-demand areas, and generates optimized public transport routes.

By combining AI reasoning with real-world geospatial data, the system enables faster, more accurate, and scalable decision-making for government agencies, ultimately improving mobility, accessibility, and urban efficiency.

Even small improvements in route planning can significantly reduce congestion impact and improve daily commuting experiences for millions of citizens.

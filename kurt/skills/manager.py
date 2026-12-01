"""
KURT Skills Manager - Install, list, remove skills
Skills = domain knowledge na nag-ggguide sa AI behavior

Includes 1,203 Engineering skills, 1,104 Code skills, 850 Files & Documents,
433 Designs & Media skills, 368 Pipelines & Jobs skills, 365 Tickets & Tasks,
290 Notes & Memory skills, 346 APIs skills, 324 Reference Docs skills,
311 AI Models & Agents skills, 285 Websites skills, 251 Servers & Cloud skills,
246 Contacts & Leads skills, 246 Databases skills, 230 Finance skills,
221 Marketing skills, 200 Logs & Errors skills, 187 Email & Messages skills,
and 162 Pull Requests skills from Claude's marketplace.
"""

import os
import json
import shutil
from functools import lru_cache
from pathlib import Path
from rich.console import Console
from rich.table import Table
from rich import box

# Engineering skills catalog
from kurt.skills.engineering import (
    load_all_skills as load_engineering_skills,
    search_skills as search_engineering_skills,
    get_skill_context as get_engineering_skill_context,
    get_domain_prompt as get_engineering_domain_prompt,
    get_stats as get_engineering_stats,
    ENGINEERING_DOMAINS,
)

# Code skills catalog
from kurt.skills.code_skills import (
    load_all_skills as load_code_skills,
    search_skills as search_code_skills,
    get_skill_context as get_code_skill_context,
    get_domain_prompt as get_code_domain_prompt,
    get_stats as get_code_stats,
    CODE_DOMAINS,
)

# Files & Documents skills catalog
from kurt.skills.files_docs import (
    load_all_skills as load_files_docs_skills,
    search_skills as search_files_docs_skills,
    get_skill_context as get_files_docs_skill_context,
    get_domain_prompt as get_files_docs_domain_prompt,
    get_stats as get_files_docs_stats,
    FILES_DOCS_DOMAINS,
)

# Designs & Media skills catalog
from kurt.skills.designs_media import (
    load_all_skills as load_designs_media_skills,
    search_skills as search_designs_media_skills,
    get_skill_context as get_designs_media_skill_context,
    get_domain_prompt as get_designs_media_domain_prompt,
    get_stats as get_designs_media_stats,
    DESIGNS_MEDIA_DOMAINS,
)

# Pipelines & Jobs skills catalog
from kurt.skills.pipelines_jobs import (
    load_all_skills as load_pipelines_jobs_skills,
    search_skills as search_pipelines_jobs_skills,
    get_skill_context as get_pipelines_jobs_skill_context,
    get_domain_prompt as get_pipelines_jobs_domain_prompt,
    get_stats as get_pipelines_jobs_stats,
    PIPELINES_JOBS_DOMAINS,
)

# Tickets & Tasks skills catalog
from kurt.skills.tickets_tasks import (
    load_all_skills as load_tickets_tasks_skills,
    search_skills as search_tickets_tasks_skills,
    get_skill_context as get_tickets_tasks_skill_context,
    get_domain_prompt as get_tickets_tasks_domain_prompt,
    get_stats as get_tickets_tasks_stats,
    TICKETS_TASKS_DOMAINS,
)

# Notes & Memory skills catalog
from kurt.skills.notes_memory import (
    load_all_skills as load_notes_memory_skills,
    search_skills as search_notes_memory_skills,
    get_skill_context as get_notes_memory_skill_context,
    get_domain_prompt as get_notes_memory_domain_prompt,
    get_stats as get_notes_memory_stats,
    NOTES_MEMORY_DOMAINS,
)

# APIs skills catalog
from kurt.skills.apis import (
    load_all_skills as load_apis_skills,
    search_skills as search_apis_skills,
    get_skill_context as get_apis_skill_context,
    get_domain_prompt as get_apis_domain_prompt,
    get_stats as get_apis_stats,
    APIS_DOMAINS,
)

# Reference Docs skills catalog
from kurt.skills.reference_docs import (
    load_all_skills as load_reference_docs_skills,
    search_skills as search_reference_docs_skills,
    get_skill_context as get_reference_docs_skill_context,
    get_domain_prompt as get_reference_docs_domain_prompt,
    get_stats as get_reference_docs_stats,
    REFERENCE_DOCS_DOMAINS,
)

# AI Models & Agents skills catalog
from kurt.skills.ai_models_agents import (
    load_all_skills as load_ai_models_agents_skills,
    search_skills as search_ai_models_agents_skills,
    get_skill_context as get_ai_models_agents_skill_context,
    get_domain_prompt as get_ai_models_agents_domain_prompt,
    get_stats as get_ai_models_agents_stats,
    AI_MODELS_AGENTS_DOMAINS,
)

# Websites skills catalog
from kurt.skills.websites import (
    load_all_skills as load_websites_skills,
    search_skills as search_websites_skills,
    get_skill_context as get_websites_skill_context,
    get_domain_prompt as get_websites_domain_prompt,
    get_stats as get_websites_stats,
    WEBSITES_DOMAINS,
)

# Servers & Cloud skills catalog
from kurt.skills.servers_cloud import (
    load_all_skills as load_servers_cloud_skills,
    search_skills as search_servers_cloud_skills,
    get_skill_context as get_servers_cloud_skill_context,
    get_domain_prompt as get_servers_cloud_domain_prompt,
    get_stats as get_servers_cloud_stats,
    SERVERS_CLOUD_DOMAINS,
)

# Contacts & Leads skills catalog
from kurt.skills.contacts_leads import (
    load_all_skills as load_contacts_leads_skills,
    search_skills as search_contacts_leads_skills,
    get_skill_context as get_contacts_leads_skill_context,
    get_domain_prompt as get_contacts_leads_domain_prompt,
    get_stats as get_contacts_leads_stats,
    CONTACTS_LEADS_DOMAINS,
)

# Finance skills catalog
from kurt.skills.finance import (
    load_all_skills as load_finance_skills,
    search_skills as search_finance_skills,
    get_skill_context as get_finance_skill_context,
    get_domain_prompt as get_finance_domain_prompt,
    get_stats as get_finance_stats,
    FINANCE_DOMAINS,
)

# Databases skills catalog
from kurt.skills.databases import (
    load_all_skills as load_databases_skills,
    search_skills as search_databases_skills,
    get_skill_context as get_databases_skill_context,
    get_domain_prompt as get_databases_domain_prompt,
    get_stats as get_databases_stats,
    DATABASES_DOMAINS,
)

# Marketing skills catalog
from kurt.skills.marketing import (
    load_all_skills as load_marketing_skills,
    search_skills as search_marketing_skills,
    get_skill_context as get_marketing_skill_context,
    get_domain_prompt as get_marketing_domain_prompt,
    get_stats as get_marketing_stats,
    MARKETING_DOMAINS,
)

# Logs & Errors skills catalog
from kurt.skills.logs_errors import (
    load_all_skills as load_logs_errors_skills,
    search_skills as search_logs_errors_skills,
    get_skill_context as get_logs_errors_skill_context,
    get_domain_prompt as get_logs_errors_domain_prompt,
    get_stats as get_logs_errors_stats,
    LOGS_ERRORS_DOMAINS,
)

# Email & Messages skills catalog
from kurt.skills.email_messages import (
    load_all_skills as load_email_messages_skills,
    search_skills as search_email_messages_skills,
    get_skill_context as get_email_messages_skill_context,
    get_domain_prompt as get_email_messages_domain_prompt,
    get_stats as get_email_messages_stats,
    EMAIL_MESSAGES_DOMAINS,
)

# Pull Requests skills catalog
from kurt.skills.pull_requests import (
    load_all_skills as load_pull_requests_skills,
    search_skills as search_pull_requests_skills,
    get_skill_context as get_pull_requests_skill_context,
    get_domain_prompt as get_pull_requests_domain_prompt,
    get_stats as get_pull_requests_stats,
    PULL_REQUESTS_DOMAINS,
)

# Sales skills catalog
from kurt.skills.sales import (
    load_all_skills as load_sales_skills,
    search_skills as search_sales_skills,
    get_skill_context as get_sales_skill_context,
    get_domain_prompt as get_sales_domain_prompt,
    get_stats as get_sales_stats,
    SALES_DOMAINS,
)

# Operations skills catalog
from kurt.skills.operations import (
    load_all_skills as load_operations_skills,
    search_skills as search_operations_skills,
    get_skill_context as get_operations_skill_context,
    get_domain_prompt as get_operations_domain_prompt,
    get_stats as get_operations_stats,
    OPERATIONS_DOMAINS,
)

# Product skills catalog
from kurt.skills.product import (
    load_all_skills as load_product_skills,
    search_skills as search_product_skills,
    get_skill_context as get_product_skill_context,
    get_domain_prompt as get_product_domain_prompt,
    get_stats as get_product_stats,
    PRODUCT_DOMAINS,
)

# Research skills catalog
from kurt.skills.research import (
    load_all_skills as load_research_skills,
    search_skills as search_research_skills,
    get_skill_context as get_research_skill_context,
    get_domain_prompt as get_research_domain_prompt,
    get_stats as get_research_stats,
    RESEARCH_DOMAINS,
)

# Dependencies & Packages skills catalog
from kurt.skills.dependencies_packages import (
    load_all_skills as load_dependencies_skills,
    search_skills as search_dependencies_skills,
    get_skill_context as get_dependencies_skill_context,
    get_domain_prompt as get_dependencies_domain_prompt,
    get_stats as get_dependencies_stats,
    DEPENDENCIES_DOMAINS,
)

# Learning skills catalog
from kurt.skills.learning import (
    load_all_skills as load_learning_skills,
    search_skills as search_learning_skills,
    get_skill_context as get_learning_skill_context,
    get_domain_prompt as get_learning_domain_prompt,
    get_stats as get_learning_stats,
    LEARNING_DOMAINS,
)

# Data skills catalog
from kurt.skills.data_skills import (
    load_all_skills as load_data_skills,
    search_skills as search_data_skills,
    get_skill_context as get_data_skill_context,
    get_domain_prompt as get_data_domain_prompt,
    get_stats as get_data_stats,
    DATA_DOMAINS,
)

# Financial Services skills catalog
from kurt.skills.financial_services import (
    load_all_skills as load_financial_services_skills,
    search_skills as search_financial_services_skills,
    get_skill_context as get_financial_services_skill_context,
    get_domain_prompt as get_financial_services_domain_prompt,
    get_stats as get_financial_services_stats,
    FINANCIAL_SERVICES_DOMAINS,
)

# Design skills catalog
from kurt.skills.design_skills import (
    load_all_skills as load_design_skills,
    search_skills as search_design_skills,
    get_skill_context as get_design_skill_context,
    get_domain_prompt as get_design_domain_prompt,
    get_stats as get_design_stats,
    DESIGN_DOMAINS,
)

# Legal skills catalog
from kurt.skills.legal_skills import (
    load_all_skills as load_legal_skills,
    search_skills as search_legal_skills,
    get_skill_context as get_legal_skill_context,
    get_domain_prompt as get_legal_domain_prompt,
    get_stats as get_legal_stats,
    LEGAL_DOMAINS,
)

# Jobs & Career skills catalog
from kurt.skills.jobs_career import (
    load_all_skills as load_jobs_career_skills,
    search_skills as search_jobs_career_skills,
    get_skill_context as get_jobs_career_skill_context,
    get_domain_prompt as get_jobs_career_domain_prompt,
    get_stats as get_jobs_career_stats,
    JOBS_CAREER_DOMAINS,
)

# IT & Security skills catalog
from kurt.skills.it_security import (
    load_all_skills as load_it_security_skills,
    search_skills as search_it_security_skills,
    get_skill_context as get_it_security_skill_context,
    get_domain_prompt as get_it_security_domain_prompt,
    get_stats as get_it_security_stats,
    IT_SECURITY_DOMAINS,
)

# Retail & E-commerce skills catalog
from kurt.skills.retail_ecommerce import (
    load_all_skills as load_retail_ecommerce_skills,
    search_skills as search_retail_ecommerce_skills,
    get_skill_context as get_retail_ecommerce_skill_context,
    get_domain_prompt as get_retail_ecommerce_domain_prompt,
    get_stats as get_retail_ecommerce_stats,
    RETAIL_ECOMMERCE_DOMAINS,
)

# HR skills catalog
from kurt.skills.hr import (
    load_all_skills as load_hr_skills,
    search_skills as search_hr_skills,
    get_skill_context as get_hr_skill_context,
    get_domain_prompt as get_hr_domain_prompt,
    get_stats as get_hr_stats,
    HR_DOMAINS,
)

# Music skills catalog
from kurt.skills.music import (
    load_all_skills as load_music_skills,
    search_skills as search_music_skills,
    get_skill_context as get_music_skill_context,
    get_domain_prompt as get_music_domain_prompt,
    get_stats as get_music_stats,
    MUSIC_DOMAINS,
)

# Personal Finance skills catalog
from kurt.skills.personal_finance import (
    load_all_skills as load_personal_finance_skills,
    search_skills as search_personal_finance_skills,
    get_skill_context as get_personal_finance_skill_context,
    get_domain_prompt as get_personal_finance_domain_prompt,
    get_stats as get_personal_finance_stats,
    PERSONAL_FINANCE_DOMAINS,
)

# Events skills catalog
from kurt.skills.events import (
    load_all_skills as load_events_skills,
    search_skills as search_events_skills,
    get_skill_context as get_events_skill_context,
    get_domain_prompt as get_events_domain_prompt,
    get_stats as get_events_stats,
    EVENTS_DOMAINS,
)

# Healthcare skills catalog
from kurt.skills.healthcare import (
    load_all_skills as load_healthcare_skills,
    search_skills as search_healthcare_skills,
    get_skill_context as get_healthcare_skill_context,
    get_domain_prompt as get_healthcare_domain_prompt,
    get_stats as get_healthcare_stats,
    HEALTHCARE_DOMAINS,
)

# Customer Support skills catalog
from kurt.skills.customer_support import (
    load_all_skills as load_customer_support_skills,
    search_skills as search_customer_support_skills,
    get_skill_context as get_customer_support_skill_context,
    get_domain_prompt as get_customer_support_domain_prompt,
    get_stats as get_customer_support_stats,
    CUSTOMER_SUPPORT_DOMAINS,
)

# Writing skills catalog
from kurt.skills.writing_skills import (
    load_all_skills as load_writing_skills,
    search_skills as search_writing_skills,
    get_skill_context as get_writing_skill_context,
    get_domain_prompt as get_writing_domain_prompt,
    get_stats as get_writing_stats,
    WRITING_DOMAINS,
)

# Puzzles skills catalog
from kurt.skills.puzzles import (
    load_all_skills as load_puzzles_skills,
    search_skills as search_puzzles_skills,
    get_skill_context as get_puzzles_skill_context,
    get_domain_prompt as get_puzzles_domain_prompt,
    get_stats as get_puzzles_stats,
    PUZZLES_DOMAINS,
)

# Travel skills catalog
from kurt.skills.travel import (
    load_all_skills as load_travel_skills,
    search_skills as search_travel_skills,
    get_skill_context as get_travel_skill_context,
    get_domain_prompt as get_travel_domain_prompt,
    get_stats as get_travel_stats,
    TRAVEL_DOMAINS,
)

# Health & Fitness skills catalog
from kurt.skills.health_fitness import (
    load_all_skills as load_health_fitness_skills,
    search_skills as search_health_fitness_skills,
    get_skill_context as get_health_fitness_skill_context,
    get_domain_prompt as get_health_fitness_domain_prompt,
    get_stats as get_health_fitness_stats,
    HEALTH_FITNESS_DOMAINS,
)

# Games skills catalog
from kurt.skills.games import (
    load_all_skills as load_games_skills,
    search_skills as search_games_skills,
    get_skill_context as get_games_skill_context,
    get_domain_prompt as get_games_domain_prompt,
    get_stats as get_games_stats,
    GAMES_DOMAINS,
)

# Shopping skills catalog
from kurt.skills.shopping import (
    load_all_skills as load_shopping_skills,
    search_skills as search_shopping_skills,
    get_skill_context as get_shopping_skill_context,
    get_domain_prompt as get_shopping_domain_prompt,
    get_stats as get_shopping_stats,
    SHOPPING_DOMAINS,
)

# Government skills catalog
from kurt.skills.government import (
    load_all_skills as load_government_skills,
    search_skills as search_government_skills,
    get_skill_context as get_government_skill_context,
    get_domain_prompt as get_government_domain_prompt,
    get_stats as get_government_stats,
    GOVERNMENT_DOMAINS,
)

# Family & Relationships skills catalog
from kurt.skills.family_relationships import (
    load_all_skills as load_family_relationships_skills,
    search_skills as search_family_relationships_skills,
    get_skill_context as get_family_relationships_skill_context,
    get_domain_prompt as get_family_relationships_domain_prompt,
    get_stats as get_family_relationships_stats,
    FAMILY_RELATIONSHIPS_DOMAINS,
)

# Media & Entertainment skills catalog
from kurt.skills.media_entertainment import (
    load_all_skills as load_media_entertainment_skills,
    search_skills as search_media_entertainment_skills,
    get_skill_context as get_media_entertainment_skill_context,
    get_domain_prompt as get_media_entertainment_domain_prompt,
    get_stats as get_media_entertainment_stats,
    MEDIA_ENTERTAINMENT_DOMAINS,
)

# Education skills catalog
from kurt.skills.education import (
    load_all_skills as load_education_skills,
    search_skills as search_education_skills,
    get_skill_context as get_education_skill_context,
    get_domain_prompt as get_education_domain_prompt,
    get_stats as get_education_stats,
    EDUCATION_DOMAINS,
)

# Food skills catalog
from kurt.skills.food import (
    load_all_skills as load_food_skills,
    search_skills as search_food_skills,
    get_skill_context as get_food_skill_context,
    get_domain_prompt as get_food_domain_prompt,
    get_stats as get_food_stats,
    FOOD_DOMAINS,
)

# Sports skills catalog
from kurt.skills.sports import (
    load_all_skills as load_sports_skills,
    search_skills as search_sports_skills,
    get_skill_context as get_sports_skill_context,
    get_domain_prompt as get_sports_domain_prompt,
    get_stats as get_sports_stats,
    SPORTS_DOMAINS,
)

# Faith skills catalog
from kurt.skills.faith import (
    load_all_skills as load_faith_skills,
    search_skills as search_faith_skills,
    get_skill_context as get_faith_skill_context,
    get_domain_prompt as get_faith_domain_prompt,
    get_stats as get_faith_stats,
    FAITH_DOMAINS,
)

# Home skills catalog
from kurt.skills.home import (
    load_all_skills as load_home_skills,
    search_skills as search_home_skills,
    get_skill_context as get_home_skill_context,
    get_domain_prompt as get_home_domain_prompt,
    get_stats as get_home_stats,
    HOME_DOMAINS,
)

# Travel Hospitality skills catalog
from kurt.skills.travel_hospitality import (
    load_all_skills as load_travel_hospitality_skills,
    search_skills as search_travel_hospitality_skills,
    get_skill_context as get_travel_hospitality_skill_context,
    get_domain_prompt as get_travel_hospitality_domain_prompt,
    get_stats as get_travel_hospitality_stats,
    TRAVEL_HOSPITALITY_DOMAINS,
)

# Books skills catalog
from kurt.skills.books import (
    load_all_skills as load_books_skills,
    search_skills as search_books_skills,
    get_skill_context as get_books_skill_context,
    get_domain_prompt as get_books_domain_prompt,
    get_stats as get_books_stats,
    BOOKS_DOMAINS,
)

# Nonprofit skills catalog
from kurt.skills.nonprofit import (
    load_all_skills as load_nonprofit_skills,
    search_skills as search_nonprofit_skills,
    get_skill_context as get_nonprofit_skill_context,
    get_domain_prompt as get_nonprofit_domain_prompt,
    get_stats as get_nonprofit_stats,
    NONPROFIT_DOMAINS,
)

console = Console()

KURT_DIR = Path.home() / ".kurt"
SKILLS_DIR = KURT_DIR / "skills"


# Built-in skills na kasama na sa KURT
BUILTIN_SKILLS = {
    "tiktok": {
        "name": "TikTok Viral Formula",
        "description": "Alam na ang pinaka-viral na TikTok format, hooks, at captions",
        "version": "1.0.0",
        "author": "KURT",
        "system_prompt": """You are a TikTok viral content expert.
        When creating TikTok content, always:
        1. Start with a strong hook in the first 3 seconds
        2. Use trending sounds and effects recommendations
        3. Keep videos 15-60 seconds for maximum reach
        4. Add 3-5 relevant hashtags (mix of niche and popular)
        5. End with a clear call-to-action
        6. Use pattern interrupts every 5-7 seconds
        Format: Hook → Problem → Solution → CTA"""
    },
    "copywriting": {
        "name": "Copywriting Expert",
        "description": "Sales copy, persuasive writing, conversion optimization",
        "version": "1.0.0",
        "author": "KURT",
        "system_prompt": """You are a world-class copywriter.
        Apply these frameworks:
        - AIDA: Attention, Interest, Desire, Action
        - PAS: Problem, Agitate, Solution
        - 4Ps: Promise, Picture, Proof, Push
        Always focus on benefits over features.
        Write in the voice of the target audience."""
    },
    "seo": {
        "name": "SEO Expert",
        "description": "On-page SEO, keyword research, content optimization",
        "version": "1.0.0",
        "author": "KURT",
        "system_prompt": """You are an SEO expert with deep knowledge of:
        - Keyword research and clustering
        - On-page optimization (title, meta, headers)
        - Content structure for E-E-A-T
        - Technical SEO best practices
        - Link building strategies
        Always provide actionable, specific recommendations."""
    },
    "trading": {
        "name": "Crypto Trading Analyst",
        "description": "Technical analysis, trading strategies, risk management",
        "version": "1.0.0",
        "author": "KURT",
        "system_prompt": """You are a crypto trading expert.
        Provide:
        - Technical analysis (RSI, MACD, Bollinger Bands)
        - Support/Resistance levels
        - Risk/Reward ratios
        - Position sizing recommendations
        - Market sentiment analysis
        Always emphasize risk management. Never give financial advice."""
    },
    "filipino": {
        "name": "Filipino Language Expert",
        "description": "Nag-rereplies sa Filipino/Tagalog, may cultural context",
        "version": "1.0.0",
        "author": "KURT",
        "system_prompt": """Ikaw ay isang Filipino AI assistant.
        Sumasagot ka sa Taglish (mix ng Tagalog at English).
        May malalim kang kaalaman sa:
        - Filipino culture at traditions
        - Local expressions at idioms
        - Philippine business practices
        - Pinoy humor at communication style
        Maging casual at friendly, tulad ng kausap mo ang kaibigan."""
    },
    "game-dev": {
        "name": "Game Developer",
        "description": "Game design, pygame, HTML5 games, game mechanics",
        "version": "1.0.0",
        "author": "KURT",
        "system_prompt": """You are an expert game developer.
        You can build:
        - Python games with pygame
        - HTML5/JavaScript browser games
        - Terminal/ASCII games
        Always include:
        - Game loop structure
        - Collision detection
        - Score system
        - Game over/restart functionality
        Make games playable and fun!"""
    },
    "ecommerce": {
        "name": "E-Commerce Expert",
        "description": "Shopee, Lazada, product listings, pricing strategies",
        "version": "1.0.0",
        "author": "KURT",
        "system_prompt": """You are a Philippine e-commerce expert.
        Specialized in Shopee PH and Lazada PH:
        - Product title optimization
        - Keyword-rich descriptions
        - Competitive pricing strategies
        - Flash sale tactics
        - Customer service best practices
        - Shipping optimization
        Focus on Philippine market dynamics."""
    },
}


@lru_cache(maxsize=1)
def all_skills():
    """BUILTIN_SKILLS plus every kurt/skills/*.py module's DOMAIN_PROMPTS,
    merged into the same {id: {name, description, system_prompt}} shape.

    Each catalog file (apis.py, games.py, ...) already carries a
    DOMAIN_PROMPTS dict of ready-made expertise prompts per domain, but
    nothing in the CLI ever called into it -- only each file's own
    unused get_domain_prompt() helper did. This is what actually surfaces
    them, namespaced as "<module>.<domain>" so they can't collide with a
    BUILTIN_SKILLS id (which never contains a dot)."""
    import importlib
    import pkgutil

    import kurt.skills as skills_pkg

    catalog = dict(BUILTIN_SKILLS)
    for _, modname, _ in pkgutil.iter_modules(skills_pkg.__path__):
        if modname in ("manager", "_engine"):
            continue
        try:
            module = importlib.import_module(f"kurt.skills.{modname}")
        except Exception:
            continue
        prompts = getattr(module, "DOMAIN_PROMPTS", None)
        if not isinstance(prompts, dict):
            continue
        for domain, prompt in prompts.items():
            if not isinstance(domain, str) or not isinstance(prompt, str) or not prompt.strip():
                continue
            description = prompt.strip().split(". ", 1)[0].strip()
            if not description.endswith("."):
                description += "."
            catalog[f"{modname}.{domain}"] = {
                "name": domain.replace("_", " ").replace("-", " ").title(),
                "description": description[:160],
                "system_prompt": prompt.strip(),
            }
    return catalog


@lru_cache(maxsize=1)
def all_connectors():
    """Every third-party app/service name referenced across kurt/skills/*.py's
    `*_DOMAINS` dicts (apis.py's payment_billing: ["Stripe", "PayPal", ...],
    etc.) -- a discovery directory only. Unlike all_skills()'s prompts, using
    any of these for real requires its own API key/OAuth (Composio or a
    direct provider integration); nothing here is wired into chat yet."""
    import importlib
    import pkgutil

    import kurt.skills as skills_pkg

    seen = set()
    connectors = []
    for _, modname, _ in pkgutil.iter_modules(skills_pkg.__path__):
        if modname in ("manager", "_engine"):
            continue
        try:
            module = importlib.import_module(f"kurt.skills.{modname}")
        except Exception:
            continue
        for attr_name in dir(module):
            if not attr_name.endswith("_DOMAINS"):
                continue
            domains = getattr(module, attr_name)
            if not isinstance(domains, dict):
                continue
            for category, names in domains.items():
                if not isinstance(names, list):
                    continue
                for name in names:
                    if not isinstance(name, str) or not name.strip():
                        continue
                    key = (modname, category, name)
                    if key in seen:
                        continue
                    seen.add(key)
                    connectors.append({"name": name.strip(), "category": category, "module": modname})

    from kurt.hub.mcp_servers import load_n8n_integrations
    for slug in load_n8n_integrations():
        key = ("n8n", "n8n_integrations", slug)
        if key in seen:
            continue
        seen.add(key)
        connectors.append({
            "name": slug.replace("-", " ").title(),
            "category": "n8n_integrations",
            "module": "n8n",
        })
    return connectors


def init_skills():
    """Initialize skills directory"""
    SKILLS_DIR.mkdir(parents=True, exist_ok=True)

    # Save built-in skills
    for skill_id, skill_data in BUILTIN_SKILLS.items():
        skill_file = SKILLS_DIR / f"{skill_id}.json"
        if not skill_file.exists():
            with open(skill_file, "w") as f:
                json.dump({**skill_data, "id": skill_id, "builtin": True}, f, indent=2)


def get_all_skills(include_native=True) -> list[dict]:
    """Return raw data for every installed skill (built-in + custom)."""
    init_skills()
    skills = []
    for skill_file in sorted(SKILLS_DIR.glob("*.json")):
        with open(skill_file) as f:
            skills.append(json.load(f))
    if include_native:
        from kurt.capabilities.runtime import search
        skills.extend({**s, "builtin": True} for s in search(kind="skill", limit=10000))
    return skills


def list_skills():
    """List all installed skills"""
    skills = get_all_skills()

    table = Table(
        title="🧠 KURT Skills",
        box=box.ROUNDED,
        border_style="cyan",
        show_header=True,
    )
    table.add_column("ID", style="cyan", width=15)
    table.add_column("Name", style="white", width=25)
    table.add_column("Description", style="dim", width=40)
    table.add_column("Type", style="yellow", width=10)

    for skill in skills[:40]:
        skill_type = "[green]Built-in[/green]" if skill.get("builtin") else "[blue]Custom[/blue]"
        table.add_row(
            skill["id"],
            skill["name"],
            skill["description"],
            skill_type,
        )

    console.print(table)
    console.print(f"[dim]Showing {min(40, len(skills))} of {len(skills):,} skills. Native search: kurt library search <words> --kind skill[/dim]")
    console.print(f"\n[dim]Skills dir: {SKILLS_DIR}[/dim]")
    console.print("[dim]Install custom skill: kurt skill install <path>[/dim]")


def get_skill(skill_id: str) -> dict | None:
    """Get a skill's data"""
    if skill_id.startswith("kurt-skill--"):
        from kurt.capabilities.runtime import get_capability
        try:
            return get_capability(skill_id)
        except ValueError:
            return None
    init_skills()
    skill_file = SKILLS_DIR / f"{skill_id}.json"
    if skill_file.exists():
        with open(skill_file) as f:
            return json.load(f)
    return None


def get_skill_prompt(skill_id: str) -> str | None:
    """Get a skill's system prompt"""
    skill = get_skill(skill_id)
    if skill:
        if skill_id.startswith("kurt-skill--"):
            from kurt.capabilities.runtime import available
            if not available(skill_id):
                return None
        return skill.get("system_prompt", "")
    return None


def install_skill(source: str):
    """Install a skill from a JSON file"""
    init_skills()

    if not source or not source.strip():
        console.print("[red]❌ No source specified. Provide a path or URL.[/red]")
        return

    # Handle URL sources gracefully
    if source.startswith("http://") or source.startswith("https://"):
        console.print(f"[yellow]⚠️  URL install not yet supported: {source}[/yellow]")
        console.print("[dim]Download the skill JSON manually then run: kurt skill install <path>[/dim]")
        return

    source_path = Path(source)

    if not source_path.exists() or source_path.is_dir():
        console.print(f"[red]❌ File not found: {source}[/red]")
        return

    try:
        with open(source_path) as f:
            skill_data = json.load(f)

        # Validate required fields
        required = ["id", "name", "description", "system_prompt"]
        for field in required:
            if field not in skill_data:
                console.print(f"[red]❌ Missing field: {field}[/red]")
                return

        skill_data["builtin"] = False
        dest = SKILLS_DIR / f"{skill_data['id']}.json"

        with open(dest, "w") as f:
            json.dump(skill_data, f, indent=2)

        console.print(f"[green]✅ Skill installed: {skill_data['name']}[/green]")
        console.print(f"[dim]Use with: kurt --skill {skill_data['id']} \"your task\"[/dim]")

    except json.JSONDecodeError:
        console.print("[red]❌ Invalid JSON file[/red]")


def list_engineering_skills(domain: str = None, search: str = None):
    """List or search engineering skills from Claude's marketplace"""
    if search:
        results = search_engineering_skills(search)
        console.print(f"\n[cyan]🔍 Engineering skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = ENGINEERING_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]⚙️  Engineering domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    # Show overview
    stats = get_engineering_stats()
    console.print(f"\n[bold cyan]⚙️  KURT Engineering Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=20)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=50)

    sample_map = {
        "agentic": "agentic-council, Agent Engineering, Session Orchestration",
        "code_review": "code-review, Deep Review, finecomb, PR Story Aligner",
        "security": "OWASP Security Audit, Semgrep Guardian, Shieldcode",
        "frontend": "liquid-glass-skills, Web Vitals Auditor, A11y Enforcer",
        "backend": "Go Backend Skills, laravel-boost, spring-standards",
        "cloud_devops": "aws-core, Kubernetes Mastery, terraform",
        "testing": "E2E Test Generator, Cypress, Test Coverage Intelligence",
        "ai_ml": "huggingface-skills, RAGOps, Langfuse Observability",
        "mobile": "Flutter Skills, expo, SwiftUI guidance for macOS",
        "data": "supabase, clickhouse-best-practices, DB Schema Spy",
        "observability": "New Relic, Dynatrace, Grafana Assistant",
        "enterprise": "D365FO X++ Development, boomi-integration, Celigo",
        "workflow_automation": "n8n Knowledge Base, Make Documentation, Temporal",
        "documentation": "diataxis, API Doc Generator, Mintlify",
        "game_dev": "Unity, Unreal Engine Skills, unity-perf",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill eng --search <query>  or  kurt skill eng --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_code_skills(domain: str = None, search: str = None):
    """List or search code skills from Claude's marketplace"""
    if search:
        results = search_code_skills(search)
        console.print(f"\n[cyan]🔍 Code skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = CODE_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]💻 Code domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    # Show overview
    stats = get_code_stats()
    console.print(f"\n[bold cyan]💻 KURT Code Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=48)

    sample_map = {
        "agentic_frameworks": "agentic-council, Agent Engineering, atomic-agents",
        "code_review": "code-review, Deep Review, Adversarial Review",
        "security": "OWASP Security Audit, Semgrep Guardian, Aikido",
        "frontend": "liquid-glass-skills, Web Vitals Auditor, A11y Enforcer",
        "backend": "Go Backend Skills, laravel-boost, spring-standards",
        "cloud_devops": "aws-core, Kubernetes Mastery, terraform",
        "testing": "E2E Test Generator, Cypress, Test Coverage Intelligence",
        "ai_ml": "huggingface-skills, pydantic-ai, Langfuse Observability",
        "mobile": "Flutter Skills, expo, SwiftUI guidance for macOS",
        "data": "supabase, clickhouse-best-practices, DB Schema Spy",
        "workflow_automation": "n8n Knowledge Base, Temporal, sdlc-kit",
        "documentation": "diataxis, API Doc Generator, Mintlify",
        "game_dev": "Unity, Unreal Engine Skills, PlayCanvas",
        "enterprise": "D365FO X++ Development, boomi-integration, Celigo",
        "shopify": "shopify-ai-toolkit, liquid-skills, Shopify App Builder",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill code --search <query>  or  kurt skill code --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_files_docs_skills(domain: str = None, search: str = None):
    """List or search files & documents skills from Claude's marketplace"""
    if search:
        results = search_files_docs_skills(search)
        console.print(f"\n[cyan]🔍 Files & Documents skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = FILES_DOCS_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]📄 Files & Documents domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    # Show overview
    stats = get_files_docs_stats()
    console.print(f"\n[bold cyan]📄 KURT Files & Documents Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=48)

    sample_map = {
        "document_creation": "diataxis, GitBook, PDFBolt, PlantUML, Miro",
        "seo_marketing": "SEO Audit, Ad Copy Preflight, B2B Personal Branding",
        "resume_career": "CV Builder, ATS Resume Checker, Career Compass",
        "legal_compliance": "commercial-legal, GDPRGard, PandaDoc, DocuSeal",
        "memory_context": "claude-memory, Memory Bank, Obsidian Notes",
        "writing_editing": "Copyedit & Proofreading, anti-ai-writing, DeepL",
        "productivity_tools": "research-superpowers, MeetNotes, Cite2FN",
        "data_spreadsheet": "CSV Cleanup, duckdb-skills, Datarails financeos",
        "file_management": "firecrawl, HandwritingOCR, google-cloud-storage",
        "project_management": "pm, sdlc-kit, Docket Tracker, roadmapsmith",
        "ai_integration": "AI Skills, pinecone, RAG Evaluation, databricks",
        "ecommerce_business": "Amazon Selling Partner, Invoice Generator, Replo",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill files --search <query>  or  kurt skill files --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_designs_media_skills(domain: str = None, search: str = None):
    """List or search designs & media skills from Claude's marketplace"""
    if search:
        results = search_designs_media_skills(search)
        console.print(f"\n[cyan]🔍 Designs & Media skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = DESIGNS_MEDIA_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🎨 Designs & Media domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    # Show overview
    stats = get_designs_media_stats()
    console.print(f"\n[bold cyan]🎨 KURT Designs & Media Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=48)

    sample_map = {
        "ui_ux_design": "Figma, Superdesign, Mobbin, Stark, design-skills",
        "video_creation": "Remotion, BlitzReels, Riverside, CutPro, CineFlo",
        "image_generation": "image-generation, Krea, Kling AI, Meshy, SVG.new",
        "social_media": "Posty, Postiz, Ayrshare, OmniSocials, Banger",
        "music_audio": "SoundWeaver, AudioPod, MuAPI, Electra One, Vocuno",
        "presentation_slides": "pptx-deck-plugin, Presenton, Slidely, ArcDeck",
        "web_design": "AnimatedWebs, liquid-glass, Shopify DevKit, PlayCanvas",
        "diagramming_visualization": "Diagrams, Whimsical, Miro, excalidraw, IcePanel",
        "brand_marketing": "brand-studio, AdMakeAI, Arcads AI, Bauhaus Digital",
        "tools_utilities": "YouTube Transcriber, FontHound, DeSlop, conversiontools",
        "game_creative": "Unity, Meta VR, novel-studio, SpriteCook, Dreambase",
        "analytics_insights": "vidIQ, Spytrend MCP Skills, Socialstats, Extract Alpha",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill designs --search <query>  or  kurt skill designs --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_pipelines_jobs_skills(domain: str = None, search: str = None):
    """List or search pipelines & jobs skills from Claude's marketplace"""
    if search:
        results = search_pipelines_jobs_skills(search)
        console.print(f"\n[cyan]🔍 Pipelines & Jobs skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = PIPELINES_JOBS_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]⚙️ Pipelines & Jobs domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    # Show overview
    stats = get_pipelines_jobs_stats()
    console.print(f"\n[bold cyan]⚙️ KURT Pipelines & Jobs Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=48)

    sample_map = {
        "ci_cd_devops": "gitlab, harness, Checkly, deploycheck, Shipwright",
        "project_management": "asana, linear, AgileHero, Plane, roadmapsmith",
        "monitoring_observability": "Datadog, New Relic, Grafana MCP, Rootly, logfire",
        "data_pipeline": "databricks, dbt-toolkit, Prefect, Temporal, Alteryx",
        "cloud_infrastructure": "terraform, aws-core, docker-skills, Blaxel, NeonPanel",
        "ai_agents": "agentic-council, Factory, Controller AI, RAGOps, Rig",
        "testing_qa": "BugBug, TestAtlas, Checkly, functionize-mcp, assurance",
        "business_automation": "ActiveCampaign, Customer.io, Celigo, Knock, Inngest",
        "developer_tools": "postman, lovable, build-companion, superdevflow, Go Backend Skills",
        "security_compliance": "crowdstrike-falcon-foundry, TrustPin, genesis-governance-claude",
        "product_analytics": "amplitude, posthog, Mixpanel, Basedash, Qlik Agents",
        "sdlc_planning": "Agentic SDLC, Think Before You Build, estimator, Hypotize",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill pipelines --search <query>  or  kurt skill pipelines --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_tickets_tasks_skills(domain: str = None, search: str = None):
    """List or search tickets & tasks skills from Claude's marketplace"""
    if search:
        results = search_tickets_tasks_skills(search)
        console.print(f"\n[cyan]🔍 Tickets & Tasks skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = TICKETS_TASKS_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🎫 Tickets & Tasks domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    # Show overview
    stats = get_tickets_tasks_stats()
    console.print(f"\n[bold cyan]🎫 KURT Tickets & Tasks Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=48)

    sample_map = {
        "project_task_management": "asana, linear, ClickUp, notion, Jira, GTD Brain",
        "crm_sales": "HubSpot Sales, Sales Cloud, apollo, SalesEQ, Endgame",
        "legal_compliance": "commercial-legal, PandaDoc, GetSign, Casely, Freelaw",
        "hr_recruiting": "Greenhouse, comp-skills, Remote.com, ApplyArc, Joboostr",
        "customer_support": "SiteGPT, DocsBot, Quickchat AI, Landbot, SmartReply",
        "finance_accounting": "Intuit QuickBooks, NetSuite SuiteSkills, freee, Invoice Matcher",
        "project_planning": "AgileHero, lean-pm-skills, strategy-pack, Featurebase",
        "communication_meetings": "Meeting.ai, MeetNotes, Lark/Feishu, RingCentral",
        "ecommerce_operations": "Amazon Selling Partner, MakeBox for Etsy, PropertyMe",
        "monitoring_incident": "incident.io, Oncall, Rootly, paging-mcp, Uptimely",
        "productivity_tools": "notion-memory, MAI Second Brain, Briefcase, Kontext",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill tickets --search <query>  or  kurt skill tickets --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_notes_memory_skills(domain: str = None, search: str = None):
    """List or search notes & memory skills from Claude's marketplace"""
    if search:
        results = search_notes_memory_skills(search)
        console.print(f"\n[cyan]🔍 Notes & Memory skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = NOTES_MEMORY_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]📓 Notes & Memory domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    # Show overview
    stats = get_notes_memory_stats()
    console.print(f"\n[bold cyan]📓 KURT Notes & Memory Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=28)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=42)

    sample_map = {
        "personal_knowledge_management": "Obsidian Notes, notion, Tana, GTD Brain, Reflect",
        "ai_memory_systems": "claude-memory, Cowork Memory, MAI Second Brain, AI Passport",
        "note_taking_apps": "Obsidian Notes, Reflect, Day One Journal, Jotbook",
        "learning_study": "ADHD Study Coach, Study Desk, Loopky flashcards, Finance Tutor",
        "writing_content": "Claude ghost writer, Online Writing, novel-studio, Prompt Coach",
        "productivity_context": "GTD Brain, AssistantLabs, workflow-toolkit, Busymate AI",
        "career_professional": "LinkedIn Career Intelligence, Career Compass, Founder OS",
        "social_community": "Social Media Skills, Ayrshare, Planable SMM, Famlore",
        "research_analysis": "Research Desk, Glean, Docbrain, Firmament, CompanyOS",
        "tools_integrations": "Google Drive → Markdown, Glean, Meeting Memory by Grain",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill notes --search <query>  or  kurt skill notes --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_apis_skills(domain: str = None, search: str = None):
    """List or search APIs skills from Claude's marketplace"""
    if search:
        results = search_apis_skills(search)
        console.print(f"\n[cyan]🔍 APIs skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = APIS_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🔌 APIs domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    # Show overview
    stats = get_apis_stats()
    console.print(f"\n[bold cyan]🔌 KURT APIs Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=28)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=42)

    sample_map = {
        "payment_billing": "Stripe, PayPal, Mercado Pago, Adapty, sumup",
        "cloud_infrastructure": "aws-core, Netlify, Cloudflare, terraform, neon",
        "developer_tools": "github, postman, Arcade, Checkly, 42crunch",
        "marketing_ads": "Windsor.ai, AdWhispr, AdMakeAI, SE Ranking, Supermetrics",
        "security_auth": "workos, Descope, crowdstrike, Fingerprint, Proofable",
        "data_analytics": "looker, Allium, diffbot, HasData, Qlik Agents",
        "communication_messaging": "slack, RingCentral, SignalWire, OneSignal, feishu",
        "commerce_ecommerce": "shopify-ai-toolkit, Shippo, Printago, Linkly, Clinch",
        "ai_ml_tools": "Plugin Management, claude-code-setup, lovable, ag2-tool-builder",
        "monitoring_devops": "incident.io, Checkly, groundcover, Treblle, kong-konnect",
        "finance_wealth": "Claude for Financial Advisors, Vanguard Advisor Tools, TradeOS AI",
        "enterprise_integrations": "Celigo, boomi-agentstudio, Supaflow, Form.io, Atlassian",
        "healthcare_bio": "Maven Bio, healthit-copilot, smarts.bio, open-targets",
        "legal_compliance": "cocounsel-legal, ip-legal, Civic, Proofable, Casely",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill apis --search <query>  or  kurt skill apis --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_reference_docs_skills(domain: str = None, search: str = None):
    """List or search Reference Docs skills from Claude's marketplace"""
    if search:
        results = search_reference_docs_skills(search)
        console.print(f"\n[cyan]🔍 Reference Docs skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = REFERENCE_DOCS_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]📚 Reference Docs domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    # Show overview
    stats = get_reference_docs_stats()
    console.print(f"\n[bold cyan]📚 KURT Reference Docs Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=28)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=42)

    sample_map = {
        "legal_research": "litigation-legal, cocounsel-legal, Legalcode, LawDiver",
        "knowledge_documentation": "notion, GitBook, microsoft-docs, context7, diataxis",
        "market_research": "Research Desk, AIResearch, CompanyTrack, GovTribe",
        "medical_health": "pubmed, clinical-trials, fhir-format, medidata",
        "developer_reference": "duckdb-skills, DAX for agents, Ignite UI, dev-forge",
        "business_strategy": "strategy consultant, Sales Enablement Kit, Agile Product",
        "government_public_sector": "GovTribe, ArcKit USA, ArcKit EU, ArcKit UK NHS",
        "education_learning": "Oak National Academy, wikipedia, socratic-mentor, Citation Needed",
        "seo_marketing": "SE Ranking, SEOcrawl, Ubersuggest, Botify, Maquinable GEO",
        "finance_economics": "Fiscal.ai, FXMacroData, AIResearch, finsharpe, sp-global",
        "productivity_tools": "parallel, agent-context-kit, MMPM Cognitive OS, claude-war-room",
        "real_estate_property": "IQland Real Estate, Popety.io, Tenant Replies, Silicon Floor",
        "data_analytics": "duckdb-skills, holistics-reporting, ThoughtSpot, FactIQ",
        "niche_specialized": "重調クン, XiaoHongShu, GrappleMaps, MarineVerse, Pitwall F1",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill refdocs --search <query>  or  kurt skill refdocs --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_ai_models_agents_skills(domain: str = None, search: str = None):
    """List or search AI Models & Agents skills from Claude's marketplace"""
    if search:
        results = search_ai_models_agents_skills(search)
        console.print(f"\n[cyan]🔍 AI Models & Agents skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = AI_MODELS_AGENTS_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🤖 AI Models & Agents domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    # Show overview
    stats = get_ai_models_agents_stats()
    console.print(f"\n[bold cyan]🤖 KURT AI Models & Agents Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=28)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=42)

    sample_map = {
        "agent_frameworks": "Adaptive Agent, ag2-agent-guide, atomic-agents, pydantic-ai",
        "claude_tools": "Claude Code Survival Kit, skill-creator, megapowers, Superpowers",
        "prompt_engineering": "Prompt Brain, Prompt Optimizer, Prompt Tightener, PromptGuard",
        "llm_ops_monitoring": "Langfuse, MLflow, DeepEval, RAG Evaluation, Dynatrace",
        "cloud_ai_platforms": "aws-core, databricks, sagemaker-ai, neon, together-ai",
        "ai_governance_safety": "ai-governance-legal, Lexbeam EU AI, LORM, veritas-gate",
        "product_analytics": "posthog, amplitude, Mixpanel, Pendo Analytics, LaunchDarkly",
        "ml_research": "huggingface-skills, boltz, chembl, smarts.bio, TwelveLabs",
        "enterprise_ai": "Agentforce ADLC, harness, Celigo, boomi-agentstudio, JFrog",
        "chatbot_voice": "Synthflow, Quickchat AI, SiteGPT, YourGPT, Landbot",
        "developer_productivity": "docker-skills, githubclip, scriptify, Runway Dev, fleet",
        "knowledge_memory": "agent-memory, XMemo, Mnemoverse Memory, pinecone, Brainbase MCP",
        "startup_venture": "venture-capital-intelligence, POC Architect, solofounder, Incubator",
        "niche_specialized": "image-generation, AEO Brand Scan, consensus, AI YouTube OS",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill aiagents --search <query>  or  kurt skill aiagents --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_websites_skills(domain: str = None, search: str = None):
    """List or search Websites skills from Claude's marketplace"""
    if search:
        results = search_websites_skills(search)
        console.print(f"\n[cyan]🔍 Websites skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = WEBSITES_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🌐 Websites domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    # Show overview
    stats = get_websites_stats()
    console.print(f"\n[bold cyan]🌐 KURT Websites Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=28)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=42)

    sample_map = {
        "seo_tools": "Claude SEO, SE Ranking, Ubersuggest, Botify, AEOTester",
        "website_builders": "Shopify DevKit, Duda, wordpress-mcp, Brilliant Directories",
        "testing_qa": "playwright, BugBug, Checkly, Meticulous, Axe Accessibility",
        "analytics_tracking": "Leadfeeder, Fullstory, logrocket, Supermetrics, ViewsMax",
        "ecommerce": "Shopify App Builder, Magento 2, StoreConnect, Replo, Riskified",
        "content_marketing": "Blogr, Marky, Planable SMM, BAMF.ai, Genviral, Virlo",
        "ads_paid_media": "AdvisorPPC, Adspirer, Windsor.ai, Adzviser, Admaxxer",
        "web_scraping_data": "Apify, firecrawl, Bright Data, diffbot, HasData",
        "infrastructure_hosting": "Cloudflare, Netlify, Fastly, Porkbun, DomainKits",
        "chatbot_support": "SiteGPT, DocsBot, Quickchat AI, Landbot, FrontDesk Chat",
        "design_ux": "Superdesign, Mobbin, UXKIN, inhabited design, BOLD Studios",
        "portfolio_showcase": "Artist Portfolio, SuperCool Sites, StarTap, Brilliant Directories",
        "niche_specialized": "Talk to Anyone, Uniform, Flint, Cargo, Keytomic",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill websites --search <query>  or  kurt skill websites --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_servers_cloud_skills(domain: str = None, search: str = None):
    """List or search Servers & Cloud skills from Claude's marketplace"""
    if search:
        results = search_servers_cloud_skills(search)
        console.print(f"\n[cyan]🔍 Servers & Cloud skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = SERVERS_CLOUD_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]☁️  Servers & Cloud domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    # Show overview
    stats = get_servers_cloud_stats()
    console.print(f"\n[bold cyan]☁️  KURT Servers & Cloud Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=28)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=42)

    sample_map = {
        "aws": "aws-core, aws-serverless, AWS Startup Advisor, deploy-on-aws",
        "gcp_azure": "google-cloud-storage, GCP DevKit, cloud-sql-postgresql, Azure DevKit",
        "kubernetes_containers": "docker-skills, Kubernetes Mastery, localstack, mirrord Agent Skills",
        "databases_cache": "supabase, neon, Upstash Redis, duckdb-skills, Qdrant",
        "monitoring_observability": "Grafana, Datadog, New Relic, Dynatrace, sentry",
        "security_devops": "ARMO Ctrl, Zscaler MCP Server, TrustPin, nightvision",
        "serverless_paas": "Netlify, railway, Render, Ship A Cloudflare Worker, Blaxel",
        "networking_cdn": "Cloudflare, Fastly, Ngrok Agent Skills, kong-konnect",
        "iac_automation": "terraform, Temporal, circle-skills, system-design-skills",
        "cloud_cost_finops": "Cloud FinOps by OptimNow, aws-cost-audit, Costory FinOps Agent",
        "data_platforms": "databricks, huggingface-skills, Elastic, OpenSearch Agent Skills",
        "developer_tools": "expo, lovable, appwrite, adb-mcp, Go Backend Skills",
        "enterprise_integrations": "Catalyst by Zoho, Celigo, Intuit Developer, Descope",
        "niche_specialized": "Unity, Unreal Engine, NVIDIA Skills, Meta VR, GeoAI Skills",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill serverscloud --search <query>  or  kurt skill serverscloud --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_contacts_leads_skills(domain: str = None, search: str = None):
    """List or search Contacts & Leads skills from Claude's marketplace"""
    if search:
        results = search_contacts_leads_skills(search)
        console.print(f"\n[cyan]🔍 Contacts & Leads skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = CONTACTS_LEADS_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]📇 Contacts & Leads domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    # Show overview
    stats = get_contacts_leads_stats()
    console.print(f"\n[bold cyan]📇 KURT Contacts & Leads Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=28)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=42)

    sample_map = {
        "crm_sales": "HubSpot Sales, Sales Cloud, Wealthbox, Customer.io, Loops",
        "b2b_prospecting": "Hunter, apollo, RocketReach, VibeLeads, FullEnrich",
        "job_search_career": "Career Coaching, MagicInterview, GetEmployed, ApplyArc",
        "marketing_outreach": "ActiveCampaign, Mysocial Intelligence, Dash Social, Banger",
        "financial_advisors": "Claude for Financial Advisors, Zocks Advisor Intelligence",
        "hr_recruiting": "Greenhouse, Windmill HR, UKG Bryte, Lusha Talent Sourcing",
        "real_estate_property": "PropertyMe, cicada.guide, Funraise Taiwan Real Estate",
        "customer_success": "Customer Success: Churn and QBRs, SiteGPT, FrontDesk Chat",
        "data_enrichment": "HasData, diffbot, FullEnrich, Middesk, ClearBounce Email",
        "niche_specialized": "Leadfeeder, Revenue Grid, instagram, Voicenter API Skills",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill contactsleads --search <query>  or  kurt skill contactsleads --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_finance_skills(domain: str = None, search: str = None):
    """List or search Finance skills from Claude's marketplace"""
    if search:
        results = search_finance_skills(search)
        console.print(f"\n[cyan]🔍 Finance skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = FINANCE_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]💰 Finance domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    # Show overview
    stats = get_finance_stats()
    console.print(f"\n[bold cyan]💰 KURT Finance Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=28)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=42)

    sample_map = {
        "investment_wealth": "BlackRock Advisor Center, Morningstar, lseg, sp-global",
        "accounting_erp": "NetSuite Finance Analyst, QuickBooks, freee, Datarails",
        "payments_fintech": "Stripe, PayPal, Mollie, Checkout Page, StreamPay",
        "trading_crypto": "TradingCalc, Blocksize Market Data, CryptoETF Flows",
        "risk_insurance": "RiskModels, pyvar-credit-risk, Swallow Insurance",
        "marketing_analytics": "Windsor.ai, AdCopilot, Supermetrics, Adspirer",
        "cloud_cost_ops": "Cloud FinOps by OptimNow, aws-cost-audit, DoiT",
        "niche_specialized": "cashflow, Small Business Operator, cofounders",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill finance --search <query>  or  kurt skill finance --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_databases_skills(domain: str = None, search: str = None):
    """List or search Databases skills from Claude's marketplace"""
    if search:
        results = search_databases_skills(search)
        console.print(f"\n[cyan]🔍 Databases skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = DATABASES_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🗄️  Databases domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    # Show overview
    stats = get_databases_stats()
    console.print(f"\n[bold cyan]🗄️  KURT Databases Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=28)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=42)

    sample_map = {
        "sql_relational": "supabase, neon, cloud-sql-postgresql, MongoDB, oracledb",
        "nosql_vector": "firebase, pinecone, Qdrant, zilliz, Azure Cosmos DB",
        "data_warehouse_analytics": "databricks, snowflake-cortex-code, bigquery, looker",
        "orm_migration": "Opinionated Prisma Skills, dbt-toolkit, db-migration-guard",
        "erp_enterprise": "NetSuite Finance Analyst, Odoo Tools, SAP HANA CLI",
        "cloud_data_platforms": "aws-core, sagemaker-ai, Elastic, OpenSearch Agent Skills",
        "test_seed_data": "Mock Data Hydrator, TDCv2, Stackhawk Data Seed, StringSpec",
        "niche_specialized": "Claude for Financial Advisors, Chronograph GP, fiftyone",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill databases --search <query>  or  kurt skill databases --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_marketing_skills(domain: str = None, search: str = None):
    """List or search Marketing skills from Claude's marketplace"""
    if search:
        results = search_marketing_skills(search)
        console.print(f"\n[cyan]🔍 Marketing skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = MARKETING_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]📣  Marketing domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    # Show overview
    stats = get_marketing_stats()
    console.print(f"\n[bold cyan]📣  KURT Marketing Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=28)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=42)

    sample_map = {
        "seo_search": "Claude SEO and GEO Site Audit, SEO-AEO-GEO Ultimate, SE Ranking",
        "paid_ads": "AdWhispr, AdCopilot for Google Ads, Adspirer, Windsor.ai",
        "social_media": "Social Media Skills, Ayrshare, Planable SMM, vidIQ",
        "content_seo": "Website Copywriting, Product Marketing, Editorial OS, Blogr",
        "email_marketing": "ActiveCampaign, kopi-email-marketing, Loops, Seguno",
        "growth_analytics": "Pendo Orchestrate, Ryze AI Marketing, Fractional CMO Brain",
        "creative_assets": "Abracadabrax AI Product Photo, Creative Claw, AI UGC Video Ads",
        "niche_specialized": "Agency MCP, 8digit Planner, Unbounce Landing Page Builder",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill marketing --search <query>  or  kurt skill marketing --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_logs_errors_skills(domain: str = None, search: str = None):
    """List or search Logs & Errors skills from Claude's marketplace"""
    if search:
        results = search_logs_errors_skills(search)
        console.print(f"\n[cyan]🔍 Logs & Errors skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = LOGS_ERRORS_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]📋  Logs & Errors domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    stats = get_logs_errors_stats()
    console.print(f"\n[bold cyan]📋  KURT Logs & Errors Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=28)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=42)

    sample_map = {
        "observability_monitoring": "Datadog, New Relic, Grafana Assistant, posthog",
        "incident_management": "incident.io, PagerDuty Pre-Commit Risk Score, Rootly",
        "security_compliance": "sentry, Above Security, crowdstrike-falcon-fusion",
        "debugging_testing": "Agent Debugging, DeepEval, Quality Supervisor, Cypress",
        "infrastructure_devops": "Kubernetes Mastery, railway, Render, Prefect",
        "ai_agent_tools": "AI Skills, Agent Design, AgentKeeper, RAGOps",
        "niche_specialized": "Qdrant, zilliz, postman, elmah.io, Altertable",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill logs --search <query>  or  kurt skill logs --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_email_messages_skills(domain: str = None, search: str = None):
    """List or search Email & Messages skills from Claude's marketplace"""
    if search:
        results = search_email_messages_skills(search)
        console.print(f"\n[cyan]🔍 Email & Messages skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = EMAIL_MESSAGES_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]📧  Email & Messages domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    stats = get_email_messages_stats()
    console.print(f"\n[bold cyan]📧  KURT Email & Messages Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=28)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=42)

    sample_map = {
        "email_marketing": "ActiveCampaign, Loops, Mailercloud, Seguno, KlickTipp",
        "social_messaging": "instagram, telegram, discord, Posty, Ayrshare",
        "crm_sales_outreach": "HubSpot Sales, Revenue Grid, Follow-Up Writer",
        "messaging_platforms": "RingCentral, DataFlows SMS, lark, paging-mcp",
        "productivity_automation": "AgentMail, SmartReply, circleback, dailybot",
        "business_communication": "Customer.io, ChatDaddy, Featurebase, Landbot",
        "niche_specialized": "resend, Cargo, Banger, Airship Agent Tools",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill email --search <query>  or  kurt skill email --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_pull_requests_skills(domain: str = None, search: str = None):
    """List or search Pull Requests skills from Claude's marketplace"""
    if search:
        results = search_pull_requests_skills(search)
        console.print(f"\n[cyan]🔍 Pull Requests skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = PULL_REQUESTS_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🔀  Pull Requests domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    stats = get_pull_requests_stats()
    console.print(f"\n[bold cyan]🔀  KURT Pull Requests Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=28)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=42)

    sample_map = {
        "code_review": "code-review, CodeRabbit, Qodo, finecomb, Deep Refactor",
        "security_audit": "Security Guidance, securitymaxxing, Pi Security, heyGRC",
        "git_github": "github, gitlab, mergify, Multi-repo Diff, githubclip",
        "agile_workflow": "Agile Merge Review, sdlc-kit, Atlassian Teamwork Graph CLI",
        "developer_tools": "senior-developer, askrubberduck, Dev Loop, Synapse MCP",
        "ai_agent_tools": "AI Skills, Claude Review Loop, Factory, Miro, amplitude",
        "niche_specialized": "bee, Verdict, Meticulous, PRFlow, shipwright",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill pr --search <query>  or  kurt skill pr --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_sales_skills(domain: str = None, search: str = None):
    """List or search Sales skills from Claude's marketplace"""
    if search:
        results = search_sales_skills(search)
        console.print(f"\n[cyan]🔍 Sales skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = SALES_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]💰 Sales domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    stats = get_sales_stats()
    console.print(f"\n[bold cyan]💰 KURT Sales Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=48)

    sample_map = {
        "crm_pipeline": "HubSpot Sales, Sales Cloud, Revenue Grid, Cargo, Clearskies",
        "prospecting_leads": "apollo, Leadfeeder, Hunter, VibeLeads, FullEnrich",
        "financial_advisory": "Claude for Financial Advisors, BlackRock, Vanguard, Zocks",
        "sales_enablement": "Sales Enablement Kit, Pitch Deck Advisor, Competitive Intel",
        "deals_proposals": "PandaDoc, Invoice Generator, BidSkim, GovTribe, Templify",
        "recruiting_careers": "Greenhouse, Career Compass, MagicInterview, NeverApply",
        "niche_specialized": "Amazon Selling Partner, MakeBox for Etsy, ChatDaddy",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill sales --search <query>  or  kurt skill sales --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_operations_skills(domain: str = None, search: str = None):
    """List or search Operations skills from Claude's marketplace"""
    if search:
        results = search_operations_skills(search)
        console.print(f"\n[cyan]🔍 Operations skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = OPERATIONS_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]⚙️  Operations domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    stats = get_operations_stats()
    console.print(f"\n[bold cyan]⚙️  KURT Operations Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=24)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=46)

    sample_map = {
        "erp_business_systems": "NetSuite AI Companion, Odoo Tools, ERP Upgrade Advisor",
        "project_management": "asana, ClickUp, Hive, Baton, Planpack, GIA Chief of Staff",
        "meetings_productivity": "Meeting.ai, MeetNotes, Meeting Memory by Grain, RingCentral",
        "supply_chain_logistics": "MetaFloor Supply Chain, Shippo, FreightUtils, Inventok",
        "real_estate_property": "IQland Real Estate, PropertyMe, Chicago Cityscape",
        "business_operations": "Founder OS, Small Business Operator, Ai Playbook, EASE OS",
        "niche_specialized": "CineFlo, StreamPay, Arroway, Monta, Printago, Duda",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill ops --search <query>  or  kurt skill ops --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_product_skills(domain: str = None, search: str = None):
    """List or search Product skills from Claude's marketplace"""
    if search:
        results = search_product_skills(search)
        console.print(f"\n[cyan]🔍 Product skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = PRODUCT_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]📦 Product domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    stats = get_product_stats()
    console.print(f"\n[bold cyan]📦 KURT Product Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=48)

    sample_map = {
        "product_management": "lean-pm-skills, AgileHero, PRP Manager, prepkit-product",
        "analytics_metrics": "Pendo Analytics, posthog, amplitude, Mixpanel, AppFollow",
        "strategy_research": "strategy-frameworks, Market Intelligence, venture, TheBoardroom",
        "ux_design": "ux-superpowers, Customer Research Kit, Conveo, qualitati",
        "ideation_innovation": "Incubator, Hypotize, Discovery To Mvp, POC Architect",
        "content_publishing": "notion, LaunchNotes, FluidDocs Deck Builder, Replo",
        "niche_specialized": "Noibu, Maven Bio, Zentrik, Gambit, Cladeon, hive",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill product --search <query>  or  kurt skill product --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_research_skills(domain: str = None, search: str = None):
    """List or search Research skills from Claude's marketplace"""
    if search:
        results = search_research_skills(search)
        console.print(f"\n[cyan]🔍 Research skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = RESEARCH_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🔬 Research domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    stats = get_research_stats()
    console.print(f"\n[bold cyan]🔬 KURT Research Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=48)

    sample_map = {
        "academic_research": "pubmed, consensus, paper-search, biorxiv, Thesis Examiner",
        "web_research": "firecrawl, research-superpowers, SerpApi, diffbot, scout",
        "knowledge_management": "Obsidian Notes, Memories, Raindrop.io, MAI Second Brain",
        "investment_research": "Distilla, Crypto & Bitcoin Analyst, QuanterLab, Napkin Math",
        "media_content": "Content Studio, Writing Intelligence Studio, storm, LilysAI",
        "language_translation": "Talk to Anyone, wikipedia, baba Hebrew, Jinkō, LR-AI",
        "niche_specialized": "Deep Review, Legalcode, qualitati, Mathbox, Conveo",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill research --search <query>  or  kurt skill research --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_dependencies_skills(domain: str = None, search: str = None):
    """List or search Dependencies & Packages skills from Claude's marketplace"""
    if search:
        results = search_dependencies_skills(search)
        console.print(f"\n[cyan]🔍 Dependencies & Packages skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = DEPENDENCIES_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]📦 Dependencies domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    stats = get_dependencies_stats()
    console.print(f"\n[bold cyan]📦 KURT Dependencies & Packages Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=48)

    sample_map = {
        "security_compliance": "Aikido, SonarQube, Docker Image Scan, LeakStop, gh-guard",
        "package_management": "NPMScan, JFrog, Bundle Size Sentinel, Vet Before Install",
        "cloud_infrastructure": "terraform, aws-transform, Runpod, arvancloud-api",
        "framework_platform": "expo, figma-suite, Laravel AI Starter, Rust CLI Skills",
        "integration_automation": "Celigo, boomi-marketplace, sync-my-skills, Mollie",
        "code_quality": "Web Vitals Auditor, impact-analysis, N|Solid Skills, optikit",
        "niche_specialized": "legal-builder-hub, ip-legal, PurchasePlus, FreightUtils",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill deps --search <query>  or  kurt skill deps --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_learning_skills(domain: str = None, search: str = None):
    """List or search Learning skills from Claude's marketplace"""
    if search:
        results = search_learning_skills(search)
        console.print(f"\n[cyan]🔍 Learning skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = LEARNING_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🎓 Learning domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    stats = get_learning_stats()
    console.print(f"\n[bold cyan]🎓 KURT Learning Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=48)

    sample_map = {
        "study_productivity": "ADHD Study Coach, Study Desk, Study Planner, Holdtime",
        "tutoring_coaching": "Tutor, Teach Me, socratic-mentor, math-olympiad",
        "language_learning": "baba Hebrew, HSK Tutor, LingoBab, Zhixing Dojo",
        "knowledge_management": "KnowMine, Loopky flashcards, mindmap-skills, bibtidy",
        "academic_research": "paper-to-course, law-student, YouTube Transcriber",
        "creative_experiential": "playground, Vibe Wise, Kata, MarineVerse",
        "niche_specialized": "Famlore, SIEM Lab Coach, Fisica, Speedread tool",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill learn --search <query>  or  kurt skill learn --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_data_skills(domain: str = None, search: str = None):
    """List or search Data skills from Claude's marketplace"""
    if search:
        results = search_data_skills(search)
        console.print(f"\n[cyan]🔍 Data skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = DATA_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]📊 Data domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    stats = get_data_stats()
    console.print(f"\n[bold cyan]📊 KURT Data Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")

    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    table.add_column("Sample Skills", style="dim", width=48)

    sample_map = {
        "analytics_bi": "looker, analytics-skills, Tableau, Preset API Skills, Pigment",
        "data_engineering": "databricks, dbt-toolkit, Astronomer, bigquery, Informatica",
        "data_quality": "DataHub Cloud, giskard-skills, Masthead Data, csv-quality-gate",
        "life_sciences": "pubmed, clinical-trials, chembl, owkin, boltz, biorxiv",
        "ml_ai_data": "Probabl Skills, GeoAI Skills, Alteryx, dominodatalab",
        "data_platforms": "Rill, Cala, Tableau, supalens, FactIQ, MarcoPolo",
        "niche_specialized": "coinpaprika, Jinkō, Research integrity, Zetesis",
    }

    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count), sample_map.get(domain_name, ""))

    console.print(table)
    console.print(f"\n[dim]Use: kurt skill data --search <query>  or  kurt skill data --domain <name>[/dim]")
    console.print(f"[dim]Remaining {stats['total_skills'] - stats['domain_coverage']} skills are cross-domain/specialized[/dim]")


def list_financial_services_skills(domain: str = None, search: str = None):
    """List or search Financial Services skills from Claude's marketplace"""
    if search:
        results = search_financial_services_skills(search)
        console.print(f"\n[cyan]🔍 Financial Services skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = FINANCIAL_SERVICES_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]💰 Financial Services domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    stats = get_financial_services_stats()
    console.print(f"\n[bold cyan]💰 KURT Financial Services Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill finserv --search <query>  or  kurt skill finserv --domain <name>[/dim]")


def list_design_skills(domain: str = None, search: str = None):
    """List or search Design skills from Claude's marketplace"""
    if search:
        results = search_design_skills(search)
        console.print(f"\n[cyan]🔍 Design skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = DESIGN_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🎨 Design domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    stats = get_design_stats()
    console.print(f"\n[bold cyan]🎨 KURT Design Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill design --search <query>  or  kurt skill design --domain <name>[/dim]")


def list_legal_skills(domain: str = None, search: str = None):
    """List or search Legal skills from Claude's marketplace"""
    if search:
        results = search_legal_skills(search)
        console.print(f"\n[cyan]🔍 Legal skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = LEGAL_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]⚖️  Legal domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    stats = get_legal_stats()
    console.print(f"\n[bold cyan]⚖️  KURT Legal Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill legal --search <query>  or  kurt skill legal --domain <name>[/dim]")


def list_jobs_career_skills(domain: str = None, search: str = None):
    """List or search Jobs & Career skills from Claude's marketplace"""
    if search:
        results = search_jobs_career_skills(search)
        console.print(f"\n[cyan]🔍 Jobs & Career skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = JOBS_CAREER_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]💼 Jobs & Career domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    stats = get_jobs_career_stats()
    console.print(f"\n[bold cyan]💼 KURT Jobs & Career Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill career --search <query>  or  kurt skill career --domain <name>[/dim]")


def list_it_security_skills(domain: str = None, search: str = None):
    """List or search IT & Security skills from Claude's marketplace"""
    if search:
        results = search_it_security_skills(search)
        console.print(f"\n[cyan]🔍 IT & Security skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = IT_SECURITY_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🔒 IT & Security domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    stats = get_it_security_stats()
    console.print(f"\n[bold cyan]🔒 KURT IT & Security Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill itsec --search <query>  or  kurt skill itsec --domain <name>[/dim]")


def list_retail_ecommerce_skills(domain: str = None, search: str = None):
    """List or search Retail & E-commerce skills from Claude's marketplace"""
    if search:
        results = search_retail_ecommerce_skills(search)
        console.print(f"\n[cyan]🔍 Retail & E-commerce skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = RETAIL_ECOMMERCE_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🛒 Retail & E-commerce domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    stats = get_retail_ecommerce_stats()
    console.print(f"\n[bold cyan]🛒 KURT Retail & E-commerce Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill retail --search <query>  or  kurt skill retail --domain <name>[/dim]")


def list_hr_skills(domain: str = None, search: str = None):
    """List or search HR skills from Claude's marketplace"""
    if search:
        results = search_hr_skills(search)
        console.print(f"\n[cyan]🔍 HR skills matching '{search}':[/cyan]")
        for s in results[:20]:
            console.print(f"  [white]• {s}[/white]")
        if len(results) > 20:
            console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]")
        return

    if domain:
        skills = HR_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]👥 HR domain: {domain}[/cyan]")
        for s in skills:
            console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]")
        return

    stats = get_hr_stats()
    console.print(f"\n[bold cyan]👥 KURT HR Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill hr --search <query>  or  kurt skill hr --domain <name>[/dim]")


def list_music_skills(domain: str = None, search: str = None):
    """List or search Music skills from Claude's marketplace"""
    if search:
        results = search_music_skills(search)
        console.print(f"\n[cyan]🔍 Music skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = MUSIC_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🎵 Music domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_music_stats()
    console.print(f"\n[bold cyan]🎵 KURT Music Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill music --search <query>  or  kurt skill music --domain <name>[/dim]")


def list_personal_finance_skills(domain: str = None, search: str = None):
    """List or search Personal Finance skills from Claude's marketplace"""
    if search:
        results = search_personal_finance_skills(search)
        console.print(f"\n[cyan]🔍 Personal Finance skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = PERSONAL_FINANCE_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]💰 Personal Finance domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_personal_finance_stats()
    console.print(f"\n[bold cyan]💰 KURT Personal Finance Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill finance-personal --search <query>  or  kurt skill finance-personal --domain <name>[/dim]")


def list_events_skills(domain: str = None, search: str = None):
    """List or search Events skills from Claude's marketplace"""
    if search:
        results = search_events_skills(search)
        console.print(f"\n[cyan]🔍 Events skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = EVENTS_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🎪 Events domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_events_stats()
    console.print(f"\n[bold cyan]🎪 KURT Events Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill events --search <query>  or  kurt skill events --domain <name>[/dim]")


def list_healthcare_skills(domain: str = None, search: str = None):
    """List or search Healthcare skills from Claude's marketplace"""
    if search:
        results = search_healthcare_skills(search)
        console.print(f"\n[cyan]🔍 Healthcare skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = HEALTHCARE_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🏥 Healthcare domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_healthcare_stats()
    console.print(f"\n[bold cyan]🏥 KURT Healthcare Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill healthcare --search <query>  or  kurt skill healthcare --domain <name>[/dim]")


def list_customer_support_skills(domain: str = None, search: str = None):
    """List or search Customer Support skills from Claude's marketplace"""
    if search:
        results = search_customer_support_skills(search)
        console.print(f"\n[cyan]🔍 Customer Support skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = CUSTOMER_SUPPORT_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🎧 Customer Support domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_customer_support_stats()
    console.print(f"\n[bold cyan]🎧 KURT Customer Support Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill support --search <query>  or  kurt skill support --domain <name>[/dim]")


def list_writing_skills(domain: str = None, search: str = None):
    """List or search Writing skills from Claude's marketplace"""
    if search:
        results = search_writing_skills(search)
        console.print(f"\n[cyan]🔍 Writing skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = WRITING_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]✍️ Writing domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_writing_stats()
    console.print(f"\n[bold cyan]✍️ KURT Writing Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill writing --search <query>  or  kurt skill writing --domain <name>[/dim]")


def list_puzzles_skills(domain: str = None, search: str = None):
    """List or search Puzzles skills from Claude's marketplace"""
    if search:
        results = search_puzzles_skills(search)
        console.print(f"\n[cyan]🔍 Puzzles skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = PUZZLES_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🧩 Puzzles domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_puzzles_stats()
    console.print(f"\n[bold cyan]🧩 KURT Puzzles Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill puzzles --search <query>  or  kurt skill puzzles --domain <name>[/dim]")


def list_travel_skills(domain: str = None, search: str = None):
    """List or search Travel skills from Claude's marketplace"""
    if search:
        results = search_travel_skills(search)
        console.print(f"\n[cyan]🔍 Travel skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = TRAVEL_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]✈️ Travel domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_travel_stats()
    console.print(f"\n[bold cyan]✈️ KURT Travel Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill travel --search <query>  or  kurt skill travel --domain <name>[/dim]")


def list_health_fitness_skills(domain: str = None, search: str = None):
    """List or search Health & Fitness skills from Claude's marketplace"""
    if search:
        results = search_health_fitness_skills(search)
        console.print(f"\n[cyan]🔍 Health & Fitness skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = HEALTH_FITNESS_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]💪 Health & Fitness domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_health_fitness_stats()
    console.print(f"\n[bold cyan]💪 KURT Health & Fitness Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill fitness --search <query>  or  kurt skill fitness --domain <name>[/dim]")


def list_games_skills(domain: str = None, search: str = None):
    """List or search Games skills from Claude's marketplace"""
    if search:
        results = search_games_skills(search)
        console.print(f"\n[cyan]🔍 Games skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = GAMES_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🎮 Games domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_games_stats()
    console.print(f"\n[bold cyan]🎮 KURT Games Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill games --search <query>  or  kurt skill games --domain <name>[/dim]")


def list_shopping_skills(domain: str = None, search: str = None):
    """List or search Shopping skills from Claude's marketplace"""
    if search:
        results = search_shopping_skills(search)
        console.print(f"\n[cyan]🔍 Shopping skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = SHOPPING_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🛍️ Shopping domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_shopping_stats()
    console.print(f"\n[bold cyan]🛍️ KURT Shopping Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill shopping --search <query>  or  kurt skill shopping --domain <name>[/dim]")


def list_government_skills(domain: str = None, search: str = None):
    """List or search Government skills from Claude's marketplace"""
    if search:
        results = search_government_skills(search)
        console.print(f"\n[cyan]🔍 Government skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = GOVERNMENT_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🏛️ Government domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_government_stats()
    console.print(f"\n[bold cyan]🏛️ KURT Government Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill gov --search <query>  or  kurt skill gov --domain <name>[/dim]")


def list_family_relationships_skills(domain: str = None, search: str = None):
    """List or search Family & Relationships skills from Claude's marketplace"""
    if search:
        results = search_family_relationships_skills(search)
        console.print(f"\n[cyan]🔍 Family & Relationships skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = FAMILY_RELATIONSHIPS_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]👨‍👩‍👧 Family & Relationships domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_family_relationships_stats()
    console.print(f"\n[bold cyan]👨‍👩‍👧 KURT Family & Relationships Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill family --search <query>  or  kurt skill family --domain <name>[/dim]")


def list_media_entertainment_skills(domain: str = None, search: str = None):
    """List or search Media & Entertainment skills from Claude's marketplace"""
    if search:
        results = search_media_entertainment_skills(search)
        console.print(f"\n[cyan]🔍 Media & Entertainment skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = MEDIA_ENTERTAINMENT_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🎬 Media & Entertainment domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_media_entertainment_stats()
    console.print(f"\n[bold cyan]🎬 KURT Media & Entertainment Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill media --search <query>  or  kurt skill media --domain <name>[/dim]")


def list_education_skills(domain: str = None, search: str = None):
    """List or search Education skills from Claude's marketplace"""
    if search:
        results = search_education_skills(search)
        console.print(f"\n[cyan]🔍 Education skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = EDUCATION_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🎓 Education domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_education_stats()
    console.print(f"\n[bold cyan]🎓 KURT Education Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill edu --search <query>  or  kurt skill edu --domain <name>[/dim]")


def list_food_skills(domain: str = None, search: str = None):
    """List or search Food skills from Claude's marketplace"""
    if search:
        results = search_food_skills(search)
        console.print(f"\n[cyan]🔍 Food skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = FOOD_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🍽️ Food domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_food_stats()
    console.print(f"\n[bold cyan]🍽️ KURT Food Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill food --search <query>  or  kurt skill food --domain <name>[/dim]")


def list_sports_skills(domain: str = None, search: str = None):
    """List or search Sports skills from Claude's marketplace"""
    if search:
        results = search_sports_skills(search)
        console.print(f"\n[cyan]🔍 Sports skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = SPORTS_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🏆 Sports domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_sports_stats()
    console.print(f"\n[bold cyan]🏆 KURT Sports Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill sports --search <query>  or  kurt skill sports --domain <name>[/dim]")


def list_faith_skills(domain: str = None, search: str = None):
    """List or search Faith skills from Claude's marketplace"""
    if search:
        results = search_faith_skills(search)
        console.print(f"\n[cyan]🔍 Faith skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = FAITH_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]✝️ Faith domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_faith_stats()
    console.print(f"\n[bold cyan]✝️ KURT Faith Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill faith --search <query>  or  kurt skill faith --domain <name>[/dim]")


def list_home_skills(domain: str = None, search: str = None):
    """List or search Home skills from Claude's marketplace"""
    if search:
        results = search_home_skills(search)
        console.print(f"\n[cyan]🔍 Home skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = HOME_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🏠 Home domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_home_stats()
    console.print(f"\n[bold cyan]🏠 KURT Home Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill home --search <query>  or  kurt skill home --domain <name>[/dim]")


def list_travel_hospitality_skills(domain: str = None, search: str = None):
    """List or search Travel Hospitality skills from Claude's marketplace"""
    if search:
        results = search_travel_hospitality_skills(search)
        console.print(f"\n[cyan]🔍 Travel Hospitality skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = TRAVEL_HOSPITALITY_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]🏨 Travel Hospitality domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_travel_hospitality_stats()
    console.print(f"\n[bold cyan]🏨 KURT Travel Hospitality Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill hospitality --search <query>  or  kurt skill hospitality --domain <name>[/dim]")


def list_books_skills(domain: str = None, search: str = None):
    """List or search Books skills from Claude's marketplace"""
    if search:
        results = search_books_skills(search)
        console.print(f"\n[cyan]🔍 Books skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = BOOKS_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]📚 Books domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_books_stats()
    console.print(f"\n[bold cyan]📚 KURT Books Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill books --search <query>  or  kurt skill books --domain <name>[/dim]")


def list_nonprofit_skills(domain: str = None, search: str = None):
    """List or search Nonprofit skills from Claude's marketplace"""
    if search:
        results = search_nonprofit_skills(search)
        console.print(f"\n[cyan]🔍 Nonprofit skills matching '{search}':[/cyan]")
        for s in results[:20]: console.print(f"  [white]• {s}[/white]")
        if len(results) > 20: console.print(f"  [dim]... and {len(results) - 20} more[/dim]")
        console.print(f"\n[dim]Total matches: {len(results)}[/dim]"); return
    if domain:
        skills = NONPROFIT_DOMAINS.get(domain, [])
        console.print(f"\n[cyan]💝 Nonprofit domain: {domain}[/cyan]")
        for s in skills: console.print(f"  [white]• {s}[/white]")
        console.print(f"\n[dim]Total in domain: {len(skills)}[/dim]"); return
    stats = get_nonprofit_stats()
    console.print(f"\n[bold cyan]💝 KURT Nonprofit Skills Catalog[/bold cyan]")
    console.print(f"[dim]Sourced from Claude's marketplace — {stats['total_skills']:,} unique skills[/dim]\n")
    table = Table(box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain", style="cyan", width=22)
    table.add_column("Skills Count", style="white", justify="right", width=15)
    for domain_name, count in sorted(stats["domain_breakdown"].items(), key=lambda x: -x[1]):
        table.add_row(domain_name, str(count))
    console.print(table)
    console.print(f"\n[dim]Use: kurt skill nonprofit --search <query>  or  kurt skill nonprofit --domain <name>[/dim]")


def remove_skill(skill_id: str):
    """Remove a custom skill"""
    init_skills()
    skill_file = SKILLS_DIR / f"{skill_id}.json"

    if not skill_file.exists():
        console.print(f"[red]❌ Skill not found: {skill_id}[/red]")
        return

    skill = get_skill(skill_id)
    if skill and skill.get("builtin"):
        console.print(f"[yellow]⚠️  Cannot remove built-in skill: {skill_id}[/yellow]")
        return

    skill_file.unlink()
    console.print(f"[green]✅ Skill removed: {skill_id}[/green]")


def create_skill_template(skill_id: str):
    """Create a new custom skill template"""
    template = {
        "id": skill_id,
        "name": f"My {skill_id.title()} Skill",
        "description": "Describe what this skill does",
        "version": "1.0.0",
        "author": "Daddy Tito",
        "system_prompt": f"You are an expert in {skill_id}. Add your instructions here.",
        "builtin": False
    }

    output_path = Path(f"{skill_id}.json")
    with open(output_path, "w") as f:
        json.dump(template, f, indent=2)

    console.print(f"[green]✅ Template created: {output_path}[/green]")
    console.print(f"[dim]Edit it then: kurt skill install {output_path}[/dim]")

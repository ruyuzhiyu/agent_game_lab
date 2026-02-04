"""
Tool definitions for GAIA Agent
Following Principle 2: Native Tool Orchestration & Decoupling
All tools are atomic and reusable
"""
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional
import requests
from bs4 import BeautifulSoup
import pandas as pd
from tavily import TavilyClient
import config


class ToolRegistry:
    """Registry for all available tools"""

    def __init__(self):
        self.tools = {}
        self._register_tools()

    def _register_tools(self):
        """Register all available tools"""
        self.tools = {
            "web_search": {
                "function": web_search,
                "description": "Search the web using Tavily API. Supports time-range filtering.",
                "parameters": {
                    "query": "Search query string",
                    "max_results": "Maximum number of results (default: 5)",
                    "search_depth": "Search depth: 'basic' or 'advanced' (default: 'advanced')",
                    "include_domains": "List of domains to include (optional)",
                    "exclude_domains": "List of domains to exclude (optional)",
                }
            },
            "fetch_url": {
                "function": fetch_url,
                "description": "Fetch content from a URL and return cleaned text",
                "parameters": {
                    "url": "URL to fetch",
                    "timeout": "Request timeout in seconds (default: 30)"
                }
            },
            "python_execute": {
                "function": python_execute,
                "description": "Execute Python code in a safe environment and return output",
                "parameters": {
                    "code": "Python code to execute",
                    "timeout": "Execution timeout in seconds (default: 60)"
                }
            },
            "read_file": {
                "function": read_file,
                "description": "Read and parse various file formats (txt, csv, json, excel, pdf)",
                "parameters": {
                    "file_path": "Path to the file (relative to data directory)",
                    "file_type": "File type hint (optional, auto-detected if not provided)"
                }
            },
            "wikipedia_search": {
                "function": wikipedia_search,
                "description": "Search Wikipedia and get article content",
                "parameters": {
                    "query": "Search query",
                    "sentences": "Number of sentences to return (default: 10)"
                }
            },
            "wikipedia_history": {
                "function": wikipedia_history,
                "description": "Get historical version of Wikipedia page at specific date",
                "parameters": {
                    "title": "Wikipedia page title",
                    "date": "Date in YYYY-MM-DD format"
                }
            },
            "wayback_machine": {
                "function": wayback_machine,
                "description": "Fetch archived version of a webpage from Wayback Machine",
                "parameters": {
                    "url": "URL to fetch",
                    "date": "Date in YYYYMMDD format (optional, gets closest available)"
                }
            },
            "github_search_issues": {
                "function": github_search_issues,
                "description": "Search GitHub issues in a repository using GitHub Search API",
                "parameters": {
                    "repo": "Repository in format 'owner/repo' (e.g., 'numpy/numpy')",
                    "query": "Search query (can include labels, keywords, etc.)",
                    "state": "Issue state: 'open', 'closed', or 'all' (default: 'all')",
                    "sort": "Sort by: 'created', 'updated', 'comments' (default: 'created')",
                    "order": "Sort order: 'asc' or 'desc' (default: 'asc')"
                }
            },
            "github_issue_events": {
                "function": github_issue_events,
                "description": "Get timeline events for a specific GitHub issue (useful for finding when labels were added)",
                "parameters": {
                    "repo": "Repository in format 'owner/repo'",
                    "issue_number": "Issue number"
                }
            },
        }

    def get_tool(self, tool_name: str):
        """Get tool by name"""
        return self.tools.get(tool_name)

    def list_tools(self) -> List[str]:
        """List all available tool names"""
        return list(self.tools.keys())

    def get_tools_description(self) -> str:
        """Get formatted description of all tools for LLM"""
        descriptions = []
        for name, tool in self.tools.items():
            desc = f"- {name}: {tool['description']}\n"
            desc += "  Parameters:\n"
            for param, param_desc in tool['parameters'].items():
                desc += f"    * {param}: {param_desc}\n"
            descriptions.append(desc)
        return "\n".join(descriptions)


# Tool implementations

def web_search(query: str, max_results: int = 5, search_depth: str = "advanced",
               include_domains: Optional[List[str]] = None,
               exclude_domains: Optional[List[str]] = None) -> Dict[str, Any]:
    """Search the web using Tavily API"""
    try:
        client = TavilyClient(api_key=config.TAVILY_API_KEY)

        search_params = {
            "query": query,
            "max_results": max_results,
            "search_depth": search_depth,
        }

        if include_domains:
            search_params["include_domains"] = include_domains
        if exclude_domains:
            search_params["exclude_domains"] = exclude_domains

        response = client.search(**search_params)

        return {
            "success": True,
            "results": response.get("results", []),
            "query": query
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "query": query
        }


def fetch_url(url: str, timeout: int = 30) -> Dict[str, Any]:
    """Fetch content from URL"""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        response = requests.get(url, headers=headers, timeout=timeout)
        response.raise_for_status()

        # Parse HTML
        soup = BeautifulSoup(response.content, 'html.parser')

        # Remove script and style elements
        for script in soup(["script", "style"]):
            script.decompose()

        # Get text
        text = soup.get_text()

        # Clean up text
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        text = '\n'.join(chunk for chunk in chunks if chunk)

        return {
            "success": True,
            "url": url,
            "content": text[:50000],  # Limit content size
            "status_code": response.status_code
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "url": url
        }


def python_execute(code: str, timeout: int = 60) -> Dict[str, Any]:
    """Execute Python code safely"""
    try:
        # Create a temporary file for the code
        temp_file = config.CACHE_DIR / "temp_code.py"
        temp_file.write_text(code, encoding='utf-8')

        # Execute the code
        result = subprocess.run(
            [sys.executable, str(temp_file)],
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(config.PROJECT_ROOT)
        )

        return {
            "success": result.returncode == 0,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "returncode": result.returncode
        }
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "error": f"Code execution timeout after {timeout} seconds"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def read_file(file_path: str, file_type: Optional[str] = None) -> Dict[str, Any]:
    """Read and parse various file formats"""
    try:
        # Resolve path (support both absolute and relative to data dir)
        path = Path(file_path)
        if not path.is_absolute():
            path = config.DATA_DIR / file_path

        if not path.exists():
            return {
                "success": False,
                "error": f"File not found: {path}"
            }

        # Auto-detect file type if not provided
        if file_type is None:
            file_type = path.suffix.lower().lstrip('.')

        # Read based on file type
        if file_type in ['txt', 'text', 'md']:
            content = path.read_text(encoding='utf-8')
            return {"success": True, "content": content, "file_type": file_type}

        elif file_type == 'json':
            with open(path, 'r', encoding='utf-8') as f:
                content = json.load(f)
            return {"success": True, "content": content, "file_type": file_type}

        elif file_type == 'jsonl':
            with open(path, 'r', encoding='utf-8') as f:
                content = [json.loads(line) for line in f]
            return {"success": True, "content": content, "file_type": file_type}

        elif file_type == 'csv':
            df = pd.read_csv(path)
            return {
                "success": True,
                "content": df.to_dict('records'),
                "shape": df.shape,
                "columns": df.columns.tolist(),
                "file_type": file_type
            }

        elif file_type in ['xlsx', 'xls']:
            df = pd.read_excel(path)
            return {
                "success": True,
                "content": df.to_dict('records'),
                "shape": df.shape,
                "columns": df.columns.tolist(),
                "file_type": file_type
            }

        elif file_type == 'pdf':
            # Will implement PDF parsing later
            return {
                "success": False,
                "error": "PDF parsing not yet implemented"
            }

        else:
            return {
                "success": False,
                "error": f"Unsupported file type: {file_type}"
            }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def wikipedia_search(query: str, sentences: int = 10) -> Dict[str, Any]:
    """Search Wikipedia"""
    try:
        import wikipedia

        # Search for the page
        search_results = wikipedia.search(query)
        if not search_results:
            return {
                "success": False,
                "error": "No results found"
            }

        # Get the first result
        page = wikipedia.page(search_results[0], auto_suggest=False)

        # Get summary
        summary = wikipedia.summary(search_results[0], sentences=sentences)

        return {
            "success": True,
            "title": page.title,
            "url": page.url,
            "summary": summary,
            "content": page.content[:10000]  # Limit content
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def wikipedia_history(title: str, date: str) -> Dict[str, Any]:
    """Get historical Wikipedia page version"""
    try:
        # Use Wikipedia API to get revision at specific date
        api_url = "https://en.wikipedia.org/w/api.php"

        params = {
            "action": "query",
            "prop": "revisions",
            "titles": title,
            "rvlimit": 1,
            "rvstart": date + "T23:59:59Z",
            "rvdir": "older",
            "rvprop": "content|timestamp",
            "format": "json"
        }

        response = requests.get(api_url, params=params)
        data = response.json()

        pages = data.get("query", {}).get("pages", {})
        page_id = list(pages.keys())[0]

        if page_id == "-1":
            return {
                "success": False,
                "error": "Page not found"
            }

        revisions = pages[page_id].get("revisions", [])
        if not revisions:
            return {
                "success": False,
                "error": "No revision found for that date"
            }

        content = revisions[0].get("*", "")
        timestamp = revisions[0].get("timestamp", "")

        return {
            "success": True,
            "title": title,
            "date": date,
            "timestamp": timestamp,
            "content": content[:20000]  # Limit content
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def wayback_machine(url: str, date: Optional[str] = None) -> Dict[str, Any]:
    """Fetch archived webpage from Wayback Machine"""
    try:
        # Wayback Machine API
        if date:
            archive_url = f"https://archive.org/wayback/available?url={url}&timestamp={date}"
        else:
            archive_url = f"https://archive.org/wayback/available?url={url}"

        response = requests.get(archive_url)
        data = response.json()

        if not data.get("archived_snapshots"):
            return {
                "success": False,
                "error": "No archived version found"
            }

        closest = data["archived_snapshots"].get("closest")
        if not closest:
            return {
                "success": False,
                "error": "No archived version found"
            }

        archived_url = closest["url"]
        archived_date = closest["timestamp"]

        # Fetch the archived page
        archived_response = requests.get(archived_url)
        soup = BeautifulSoup(archived_response.content, 'html.parser')

        # Remove script and style
        for script in soup(["script", "style"]):
            script.decompose()

        text = soup.get_text()
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        text = '\n'.join(chunk for chunk in chunks if chunk)

        return {
            "success": True,
            "url": url,
            "archived_url": archived_url,
            "archived_date": archived_date,
            "content": text[:50000]
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def github_search_issues(repo: str, query: str, state: str = "all",
                        sort: str = "created", order: str = "asc") -> Dict[str, Any]:
    """Search GitHub issues using GitHub Search API"""
    try:
        # Use GitHub Search API for better label support
        search_query = f"repo:{repo} is:issue {query}"

        # Add state filter
        if state != "all":
            search_query += f" is:{state}"

        api_url = "https://api.github.com/search/issues"

        params = {
            "q": search_query,
            "sort": sort,
            "order": order,
            "per_page": 30
        }

        headers = {
            'Accept': 'application/vnd.github.v3+json',
            'User-Agent': 'GAIA-Agent'
        }

        response = requests.get(api_url, params=params, headers=headers)
        response.raise_for_status()

        data = response.json()
        issues = data.get("items", [])

        # Format results
        results = []
        for issue in issues[:20]:  # Limit to 20 results
            labels = [label["name"] for label in issue.get("labels", [])]
            results.append({
                "number": issue["number"],
                "title": issue["title"],
                "state": issue["state"],
                "created_at": issue["created_at"],
                "updated_at": issue["updated_at"],
                "labels": labels,
                "url": issue["html_url"],
                "body": (issue.get("body") or "")[:500]  # Limit body length
            })

        return {
            "success": True,
            "repo": repo,
            "count": len(results),
            "total_count": data.get("total_count", 0),
            "issues": results
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def github_issue_events(repo: str, issue_number: int) -> Dict[str, Any]:
    """
    Get timeline events for a specific GitHub issue
    Useful for finding when labels were added
    """
    try:
        api_url = f"https://api.github.com/repos/{repo}/issues/{issue_number}/events"

        headers = {
            'Accept': 'application/vnd.github.v3+json',
            'User-Agent': 'GAIA-Agent'
        }

        response = requests.get(api_url, headers=headers)
        response.raise_for_status()

        events = response.json()

        # Format events
        formatted_events = []
        for event in events:
            event_data = {
                "event": event.get("event"),
                "created_at": event.get("created_at"),
                "actor": event.get("actor", {}).get("login") if event.get("actor") else None,
            }

            # Add label info if it's a labeled/unlabeled event
            if event.get("event") in ["labeled", "unlabeled"]:
                label = event.get("label", {})
                event_data["label"] = label.get("name")

            formatted_events.append(event_data)

        return {
            "success": True,
            "repo": repo,
            "issue_number": issue_number,
            "events": formatted_events
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


# Create global registry instance
tool_registry = ToolRegistry()

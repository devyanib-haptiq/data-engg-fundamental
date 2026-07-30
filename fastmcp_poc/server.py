from fastmcp import FastMCP

mcp = FastMCP("Foundations POC")


@mcp.tool
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b


@mcp.tool
def echo(text: str) -> str:
    """Echo back the provided text, uppercased."""
    return text.upper()


@mcp.resource("data://status")
def status() -> dict:
    """Static resource describing this server."""
    return {"service": "fastmcp-foundations-poc", "version": "0.1.0"}


@mcp.resource("greeting://{name}")
def greeting(name: str) -> str:
    """Dynamic resource template: personalized greeting for a given name."""
    return f"Hello, {name}! This resource was generated dynamically."


if __name__ == "__main__":
    mcp.run()

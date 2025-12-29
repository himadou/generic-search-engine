import markdown
from typing import Union, List, Optional, Dict, Any
import logging

# Set up logging
logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)


def markdown_to_html(
    content: Union[str, List[str]], 
    extensions: Optional[List[str]] = None,
    extension_configs: Optional[Dict[str, Dict[str, Any]]] = None,
    output_format: str = 'html5',
    separate_items: bool = True,
    markdown_kwargs: Optional[Dict[str, Any]] = None
) -> str:
    """
    Convert markdown content to HTML robustly.
    
    Args:
        content: String or list of strings to convert
        extensions: List of markdown extensions to use
        extension_configs: Configuration for extensions
        output_format: Output format ('html5', 'xhtml', 'xhtml1')
        separate_items: If True, add blank lines between list items
        markdown_kwargs: Additional kwargs for markdown.markdown()
    
    Returns:
        HTML string
        
    Raises:
        TypeError: If content is not string or list
        ValueError: If content is empty or contains invalid data
    """
    
    # Input validation
    if content is None:
        raise ValueError("Content cannot be None")
    
    if isinstance(content, str):
        if not content.strip():
            logger.warning("Empty string provided, returning empty HTML")
            return ""
        markdown_content = content
        
    elif isinstance(content, list):
        if not content:
            logger.warning("Empty list provided, returning empty HTML")
            return ""
        
        # Validate all items are strings
        for i, item in enumerate(content):
            if not isinstance(item, str):
                raise TypeError(
                    f"All list items must be strings. Item at index {i} is type {type(item).__name__}"
                )
        
        # Join with empty lines between items if requested
        separator = "\n\n" if separate_items else "\n"
        markdown_content = separator.join(item.strip() for item in content if item.strip())
        
        if not markdown_content:
            logger.warning("List contains only empty strings, returning empty HTML")
            return ""
    else:
        raise TypeError(
            f"Content must be str or list, got {type(content).__name__}"
        )
    
    # Default extensions (GitHub Flavored Markdown + extras)
    if extensions is None:
        extensions = [
            'extra',           # Tables, footnotes, abbreviations, etc.
            'codehilite',      # Syntax highlighting (requires Pygments)
            'fenced_code',     # Fenced code blocks
            'tables',          # Improved table support
            'toc',             # Table of contents
            'sane_lists',      # Smarter list behavior
            'nl2br',           # Convert newlines to <br>
            'smarty',          # Smart quotes, dashes, ellipses
            'admonition',      # Admonition blocks (!!! note)
            'attr_list',       # Add attributes to elements
        ]
    
    # Default extension configurations
    if extension_configs is None:
        extension_configs = {
            'codehilite': {
                'use_pygments': True,
                'css_class': 'highlight',
                'guess_lang': True,
                'linenums': False,
            },
            'toc': {
                'title': 'Table of Contents',
                'toc_depth': '2-6',
                'anchorlink': True,
                'permalink': True,
            },
            'footnotes': {
                'UNIQUE_IDS': True,
                'BACKLINK_TEXT': '↩',
            },
            'admonition': {},  # Use default admonition styles
        }
    
    # Additional markdown arguments
    if markdown_kwargs is None:
        markdown_kwargs = {}
    
    # Set safe_mode to False (deprecated in newer versions)
    # but handle it gracefully
    if 'safe_mode' not in markdown_kwargs:
        markdown_kwargs['safe_mode'] = False
    
    try:
        # Convert markdown to HTML
        html_output = markdown.markdown(
            markdown_content,
            extensions=extensions,
            extension_configs=extension_configs,
            output_format=output_format,
            **markdown_kwargs
        )
        
        # Log conversion (debug level)
        logger.debug(f"Converted {len(markdown_content)} chars to HTML")
        
        return html_output
        
    except ImportError as e:
        # Handle missing dependencies gracefully
        logger.error(f"Missing dependency: {e}")
        
        # Try with minimal extensions
        minimal_extensions = ['extra', 'fenced_code', 'tables']
        try:
            html_output = markdown.markdown(
                markdown_content,
                extensions=minimal_extensions,
                output_format=output_format,
                **markdown_kwargs
            )
            logger.warning("Used minimal extensions due to missing dependencies")
            return html_output
        except Exception as fallback_error:
            raise RuntimeError(
                f"Markdown conversion failed even with minimal extensions: {fallback_error}"
            ) from e
            
    except Exception as e:
        logger.error(f"Markdown conversion failed: {e}")
        
        # Provide helpful error message
        if "codehilite" in str(e) and "Pygments" in str(e):
            raise ImportError(
                "Pygments is required for syntax highlighting. "
                "Install with: pip install pygments\n"
                "Or remove 'codehilite' from extensions."
            ) from e
        
        # For other errors, try basic conversion
        logger.info("Attempting basic markdown conversion...")
        try:
            html_output = markdown.markdown(
                markdown_content,
                extensions=['extra'],  # Most reliable extension
                output_format=output_format
            )
            return html_output
        except:
            # Last resort: plain conversion
            logger.warning("Using plain markdown conversion (no extensions)")
            return markdown.markdown(markdown_content)


# Helper functions for common use cases
def markdown_to_html_simple(content: Union[str, List[str]]) -> str:
    """
    Simple conversion with default extensions.
    """
    return markdown_to_html(content)


def markdown_to_html_safe(
    content: Union[str, List[str]],
    allowed_tags: Optional[List[str]] = None,
    allowed_attrs: Optional[Dict[str, List[str]]] = None
) -> str:
    """
    Convert markdown to HTML with sanitization.
    
    Requires: pip install bleach
    """
    try:
        from bleach import clean
    except ImportError:
        raise ImportError(
            "Bleach is required for safe HTML output. "
            "Install with: pip install bleach"
        )
    
    # Convert markdown
    html = markdown_to_html(content)
    
    # Default allowed tags (conservative)
    if allowed_tags is None:
        allowed_tags = [
            # Basic text
            'p', 'br', 'hr',
            # Headings
            'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
            # Formatting
            'strong', 'em', 'b', 'i', 'code', 'pre', 'blockquote',
            # Lists
            'ul', 'ol', 'li',
            # Links and images
            'a', 'img',
            # Tables
            'table', 'thead', 'tbody', 'tr', 'th', 'td',
            # Code highlighting
            'div', 'span'
        ]
    
    # Default allowed attributes
    if allowed_attrs is None:
        allowed_attrs = {
            'a': ['href', 'title', 'rel', 'target'],
            'img': ['src', 'alt', 'title', 'width', 'height'],
            'div': ['class'],
            'span': ['class'],
            'code': ['class'],
            'pre': ['class'],
        }
    
    # Sanitize HTML
    safe_html = clean(html, tags=allowed_tags, attributes=allowed_attrs)
    
    return safe_html


def markdown_to_html_with_highlighting(
    content: Union[str, List[str]],
    style: str = 'default',
    linenums: bool = False
) -> str:
    """
    Convert markdown with syntax highlighting.
    
    Requires: pip install pygments
    """
    extension_configs = {
        'codehilite': {
            'use_pygments': True,
            'css_class': f'highlight {style}',
            'linenums': linenums,
            'linenostart': 1,
            'guess_lang': True,
        }
    }
    
    return markdown_to_html(content, extension_configs=extension_configs)



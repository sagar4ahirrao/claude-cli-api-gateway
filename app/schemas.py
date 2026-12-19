from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Union, Literal

# --- OpenAI Compatible Schemas ---

class Message(BaseModel):
    role: str
    content: Optional[Union[str, List[Dict[str, Any]]]] = None
    name: Optional[str] = None
    tool_calls: Optional[List[Dict[str, Any]]] = None
    tool_call_id: Optional[str] = None

class FunctionDef(BaseModel):
    name: str
    description: Optional[str] = None
    parameters: Optional[Dict[str, Any]] = None

class ToolDef(BaseModel):
    type: str = "function"
    function: FunctionDef

class ChatCompletionRequest(BaseModel):
    model: Optional[str] = "claude-cli"
    messages: List[Message]
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    stream: Optional[bool] = False
    tools: Optional[List[ToolDef]] = None
    tool_choice: Optional[Any] = None
    response_format: Optional[Dict[str, Any]] = None
    user: Optional[str] = None

class ChatCompletionChoice(BaseModel):
    index: int
    message: Dict[str, Any]
    finish_reason: Optional[str] = "stop"

class ChatCompletionResponse(BaseModel):
    id: str
    object: str = "chat.completion"
    created: int
    model: str
    choices: List[Dict[str, Any]]
    usage: Dict[str, int] = Field(default_factory=lambda: {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0})

# --- Anthropic Messages Compatible Schemas ---

class AnthropicMessage(BaseModel):
    role: str
    content: Union[str, List[Dict[str, Any]]]

class AnthropicMessagesRequest(BaseModel):
    model: Optional[str] = "claude-cli"
    messages: List[AnthropicMessage]
    system: Optional[str] = None
    max_tokens: Optional[int] = 1024
    temperature: Optional[float] = None
    stream: Optional[bool] = False
    tools: Optional[List[Dict[str, Any]]] = None
    tool_choice: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None

class AnthropicContentBlock(BaseModel):
    type: str
    text: Optional[str] = None

class AnthropicUsage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0

class AnthropicMessagesResponse(BaseModel):
    id: str
    type: str = "message"
    role: str = "assistant"
    model: str
    content: List[Dict[str, Any]]
    stop_reason: Optional[str] = "end_turn"
    usage: AnthropicUsage = Field(default_factory=AnthropicUsage)

# --- Direct / Custom Schemas ---

class DirectClaudeRequest(BaseModel):
    prompt: str = Field(..., description="System instruction / task prompt")
    payload: str = Field("", description="Input payload passed via stdin")
    json_schema: Optional[Dict[str, Any]] = Field(None, description="Optional JSON schema for structured output")
    model: Optional[str] = Field(None, description="Optional model name to pass to CLI")
    timeout: Optional[int] = Field(None, description="Optional timeout in seconds")

class DirectClaudeResponse(BaseModel):
    output: Union[str, Dict[str, Any], None]
    total_cost_usd: Optional[float] = None
    session_id: Optional[str] = None
    is_error: bool = False

# --- Models endpoint ---

class ModelObject(BaseModel):
    id: str
    object: str = "model"
    created: int = 0
    owned_by: str = "claude-cli-wrapper"

class ModelListResponse(BaseModel):
    object: str = "list"
    data: List[ModelObject]

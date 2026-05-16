# Customer Success Digital FTE - Complete Implementation Roadmap

## Document Overview
This roadmap provides step-by-step implementation guidance that connects all specification documents into a coherent development plan.

---

## Phase 1: INCUBATION (Hours 1-16) - Discovery & Prototyping

### 1.1 Environment Setup (Hour 1)
**Tools Required:**
- Claude Code (for exploration and prototyping)
- Python 3.11+
- Node.js 18+ (for MCP server)
- Docker Desktop (for local database testing)
- Git (for version control)

**Actions:**
```bash
# Create project structure
mkdir -p customer-success-fte/{context,src,tests,specs}
cd customer-success-fte

# Initialize project
git init
python -m venv venv
source venv/bin/activate  # or `venv\Scripts\activate` on Windows
pip install anthropic mcp python-docx pandas

# Initialize Node.js for MCP
npm init -y
npm install @modelcontextprotocol/sdk
```

**Context Files to Prepare:**
1. `context/company-profile.md` - Fictional SaaS company details
2. `context/product-docs.md` - Product documentation for knowledge base
3. `context/sample-tickets.json` - 50+ multi-channel customer queries
4. `context/escalation-rules.md` - When to involve humans
5. `context/brand-voice.md` - Company communication style

### 1.2 Initial Exploration with Claude Code (Hours 2-4)
**Objective:** Understand the problem space and discover hidden requirements

**Prompt Template for Claude Code:**
```
I need to build a Customer Success AI agent for a SaaS company.

The agent should:
- Answer customer questions from product documentation
- Accept tickets from THREE channels: Gmail, WhatsApp, and Web Form
- Know when to escalate to humans
- Track all interactions with channel source metadata

I've provided company context in the /context folder.

Help me explore what this system should look like. Start by:
1. Analyzing the sample tickets in context/sample-tickets.json
2. Identifying patterns across channels (email vs WhatsApp vs web)
3. Extracting common questions and edge cases
4. Suggesting a data model for tracking conversations

Create a discovery log in specs/discovery-log.md documenting:
- Key patterns found
- Edge cases identified
- Required capabilities
- Channel-specific considerations
```

**Expected Discoveries:**
- Email queries tend to be longer and more detailed
- WhatsApp messages are conversational and may have multiple rounds
- Web form submissions often lack context
- Need for customer identity resolution across channels
- Sentiment degradation over conversation requires detection
- Response length must vary by channel

**Deliverables:**
- `specs/discovery-log.md` - Documented patterns and insights
- `specs/edge-cases.md` - List of 20+ edge cases with handling strategies

### 1.3 Core Loop Prototyping (Hours 5-9)
**Objective:** Build working prototype with basic interaction loop

**Implementation Steps:**

**Step 1: Message Normalization**
```python
# src/channels/normalizer.py
from enum import Enum
from datetime import datetime
from typing import Dict, Any

class Channel(str, Enum):
    EMAIL = "email"
    WHATSAPP = "whatsapp"
    WEB_FORM = "web_form"

class MessageNormalizer:
    """Normalize messages from all channels to unified format."""
    
    def normalize(self, raw_message: Dict[str, Any], channel: Channel) -> Dict[str, Any]:
        """
        Convert channel-specific message to standard format.
        
        Returns:
            {
                'channel': Channel enum,
                'customer_identifier': str (email or phone),
                'content': str,
                'timestamp': datetime,
                'metadata': dict (channel-specific data)
            }
        """
        if channel == Channel.EMAIL:
            return self._normalize_email(raw_message)
        elif channel == Channel.WHATSAPP:
            return self._normalize_whatsapp(raw_message)
        else:
            return self._normalize_webform(raw_message)
    
    def _normalize_email(self, msg: Dict) -> Dict:
        return {
            'channel': Channel.EMAIL,
            'customer_identifier': msg['from_email'],
            'content': f"Subject: {msg['subject']}\n\n{msg['body']}",
            'timestamp': datetime.fromisoformat(msg['received_at']),
            'metadata': {
                'thread_id': msg.get('thread_id'),
                'message_id': msg.get('message_id')
            }
        }
    
    def _normalize_whatsapp(self, msg: Dict) -> Dict:
        return {
            'channel': Channel.WHATSAPP,
            'customer_identifier': msg['from_phone'],
            'content': msg['body'],
            'timestamp': datetime.fromisoformat(msg['timestamp']),
            'metadata': {
                'profile_name': msg.get('profile_name'),
                'message_sid': msg.get('sid')
            }
        }
    
    def _normalize_webform(self, msg: Dict) -> Dict:
        return {
            'channel': Channel.WEB_FORM,
            'customer_identifier': msg['email'],
            'content': f"Category: {msg['category']}\n\n{msg['message']}",
            'timestamp': datetime.utcnow(),
            'metadata': {
                'form_id': msg.get('form_id'),
                'priority': msg.get('priority', 'medium')
            }
        }
```

**Step 2: Knowledge Base Search (Prototype)**
```python
# src/agent/knowledge_search.py
from typing import List, Dict
import json

class SimpleKnowledgeBase:
    """Prototype knowledge base using keyword matching."""
    
    def __init__(self, docs_path: str = "context/product-docs.md"):
        self.documents = self._load_documents(docs_path)
    
    def _load_documents(self, path: str) -> List[Dict]:
        """Load and parse documentation."""
        # Simple markdown parser
        docs = []
        with open(path, 'r') as f:
            content = f.read()
            # Split by headers
            sections = content.split('## ')
            for section in sections[1:]:  # Skip preamble
                lines = section.split('\n')
                title = lines[0].strip()
                body = '\n'.join(lines[1:]).strip()
                docs.append({
                    'title': title,
                    'content': body,
                    'category': self._infer_category(title)
                })
        return docs
    
    def _infer_category(self, title: str) -> str:
        """Simple category inference."""
        title_lower = title.lower()
        if 'api' in title_lower or 'integration' in title_lower:
            return 'api'
        elif 'billing' in title_lower or 'payment' in title_lower:
            return 'billing'
        elif 'feature' in title_lower or 'how to' in title_lower:
            return 'features'
        return 'general'
    
    def search(self, query: str, max_results: int = 5) -> List[Dict]:
        """
        Simple keyword-based search (will be replaced with vector search).
        """
        query_lower = query.lower()
        query_words = set(query_lower.split())
        
        # Score documents by keyword overlap
        scored_docs = []
        for doc in self.documents:
            content_lower = (doc['title'] + ' ' + doc['content']).lower()
            content_words = set(content_lower.split())
            
            # Calculate overlap
            overlap = len(query_words & content_words)
            if overlap > 0:
                scored_docs.append({
                    **doc,
                    'score': overlap / len(query_words)
                })
        
        # Sort by score and return top results
        scored_docs.sort(key=lambda x: x['score'], reverse=True)
        return scored_docs[:max_results]
```

**Step 3: Response Generation with Channel Awareness**
```python
# src/agent/response_formatter.py
from channels.normalizer import Channel

class ResponseFormatter:
    """Format responses appropriately for each channel."""
    
    CHANNEL_CONFIGS = {
        Channel.EMAIL: {
            'max_length': 500,  # words
            'style': 'formal',
            'include_greeting': True,
            'include_signature': True
        },
        Channel.WHATSAPP: {
            'max_length': 300,  # characters
            'style': 'conversational',
            'include_greeting': False,
            'include_signature': False
        },
        Channel.WEB_FORM: {
            'max_length': 300,  # words
            'style': 'semi-formal',
            'include_greeting': False,
            'include_signature': True
        }
    }
    
    def format(self, content: str, channel: Channel, customer_name: str = None) -> str:
        """Format response for channel."""
        config = self.CHANNEL_CONFIGS[channel]
        
        # Build response parts
        parts = []
        
        if config['include_greeting'] and customer_name:
            parts.append(f"Dear {customer_name},")
            parts.append("")
        
        # Adjust content length
        if channel == Channel.WHATSAPP:
            # Character limit for WhatsApp
            if len(content) > config['max_length']:
                content = content[:config['max_length']-3] + "..."
        else:
            # Word limit for email/web
            words = content.split()
            if len(words) > config['max_length']:
                content = ' '.join(words[:config['max_length']]) + "..."
        
        parts.append(content)
        parts.append("")
        
        if config['include_signature']:
            if channel == Channel.EMAIL:
                parts.append("Best regards,")
                parts.append("TechCorp Support Team")
                parts.append("")
                parts.append("---")
                parts.append("This response was generated by our AI assistant.")
            else:
                parts.append("---")
                parts.append("TechCorp AI Support")
        
        return '\n'.join(parts)
```

**Iteration Prompts for Claude Code:**
```
# After basic version works:
"Test with edge case: empty customer message. Add validation."

# Channel-specific refinement:
"WhatsApp responses are too formal. Make them more conversational:
- Remove 'Dear Customer'
- Use shorter sentences
- Add friendly emoji where appropriate"

# Knowledge base improvement:
"The search isn't finding password reset docs. Improve keyword matching
or suggest vector search approach."

# Sentiment handling:
"Add sentiment detection. If customer message contains words like
'frustrated', 'angry', 'terrible', flag for escalation."
```

**Deliverables:**
- Working prototype in `src/` directory
- Test cases in `tests/test_prototype.py`
- Performance baseline measurements

### 1.4 Memory & State Management (Hours 10-12)
**Objective:** Add conversation memory and context tracking

**Implementation:**
```python
# src/agent/conversation_memory.py
from typing import List, Dict, Optional
from datetime import datetime
import json

class ConversationMemory:
    """In-memory conversation tracking (will be PostgreSQL in production)."""
    
    def __init__(self):
        self.conversations = {}  # conversation_id -> messages
        self.customer_conversations = {}  # customer_id -> [conversation_ids]
    
    def create_conversation(self, customer_id: str, channel: str) -> str:
        """Create new conversation thread."""
        conversation_id = f"conv_{datetime.utcnow().timestamp()}"
        self.conversations[conversation_id] = {
            'customer_id': customer_id,
            'channel': channel,
            'started_at': datetime.utcnow(),
            'messages': [],
            'sentiment_history': [],
            'topics': []
        }
        
        if customer_id not in self.customer_conversations:
            self.customer_conversations[customer_id] = []
        self.customer_conversations[customer_id].append(conversation_id)
        
        return conversation_id
    
    def add_message(
        self,
        conversation_id: str,
        role: str,  # 'customer' or 'agent'
        content: str,
        sentiment: Optional[float] = None
    ):
        """Add message to conversation."""
        if conversation_id not in self.conversations:
            raise ValueError(f"Conversation {conversation_id} not found")
        
        conv = self.conversations[conversation_id]
        message = {
            'role': role,
            'content': content,
            'timestamp': datetime.utcnow(),
            'sentiment': sentiment
        }
        conv['messages'].append(message)
        
        if sentiment is not None:
            conv['sentiment_history'].append(sentiment)
    
    def get_conversation_history(
        self,
        customer_id: str,
        max_messages: int = 20
    ) -> List[Dict]:
        """Get customer's complete history across all conversations."""
        conversation_ids = self.customer_conversations.get(customer_id, [])
        
        all_messages = []
        for conv_id in conversation_ids:
            conv = self.conversations[conv_id]
            for msg in conv['messages']:
                all_messages.append({
                    **msg,
                    'conversation_id': conv_id,
                    'channel': conv['channel']
                })
        
        # Sort by timestamp
        all_messages.sort(key=lambda x: x['timestamp'])
        return all_messages[-max_messages:]
    
    def get_sentiment_trend(self, conversation_id: str) -> str:
        """Analyze sentiment trend."""
        conv = self.conversations.get(conversation_id)
        if not conv or len(conv['sentiment_history']) < 2:
            return "neutral"
        
        recent = conv['sentiment_history'][-3:]
        avg = sum(recent) / len(recent)
        
        if avg < 0.3:
            return "negative"
        elif avg > 0.7:
            return "positive"
        return "neutral"
```

**Deliverables:**
- Conversation memory implementation
- Tests for cross-channel context
- Documented edge cases for memory management

### 1.5 MCP Server Creation (Hours 13-15)
**Objective:** Expose prototype capabilities as MCP tools

**Complete MCP Server Implementation:**
```typescript
// src/mcp_server.ts
import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
} from "@modelcontextprotocol/sdk/types.js";
import { PythonShell } from 'python-shell';

// Tool definitions
const TOOLS = [
  {
    name: "search_knowledge_base",
    description: "Search product documentation for relevant information. Use this when the customer asks about product features, usage, or troubleshooting.",
    inputSchema: {
      type: "object",
      properties: {
        query: {
          type: "string",
          description: "Search query from customer question"
        },
        max_results: {
          type: "number",
          description: "Maximum number of results (default: 5)",
          default: 5
        },
        category: {
          type: "string",
          description: "Filter by category: api, billing, features, general",
          enum: ["api", "billing", "features", "general"]
        }
      },
      required: ["query"]
    }
  },
  {
    name: "create_ticket",
    description: "Create a support ticket to track this interaction. ALWAYS call this at the start of a conversation. Include the channel source.",
    inputSchema: {
      type: "object",
      properties: {
        customer_id: {
          type: "string",
          description: "Customer identifier (email or phone)"
        },
        issue: {
          type: "string",
          description: "Customer's issue or question"
        },
        priority: {
          type: "string",
          description: "Priority level",
          enum: ["low", "medium", "high"],
          default: "medium"
        },
        channel: {
          type: "string",
          description: "Source channel",
          enum: ["email", "whatsapp", "web_form"]
        }
      },
      required: ["customer_id", "issue", "channel"]
    }
  },
  {
    name: "get_customer_history",
    description: "Get customer's complete interaction history across ALL channels. Use this to understand context from previous conversations.",
    inputSchema: {
      type: "object",
      properties: {
        customer_id: {
          type: "string",
          description: "Customer identifier"
        },
        max_messages: {
          type: "number",
          description: "Maximum messages to return (default: 20)",
          default: 20
        }
      },
      required: ["customer_id"]
    }
  },
  {
    name: "escalate_to_human",
    description: "Escalate conversation to human support. Use when: customer asks about pricing/refunds, sentiment is negative, you cannot find information, or customer explicitly requests human help.",
    inputSchema: {
      type: "object",
      properties: {
        ticket_id: {
          type: "string",
          description: "Ticket to escalate"
        },
        reason: {
          type: "string",
          description: "Reason for escalation",
          enum: ["pricing", "refund", "legal", "sentiment", "customer_request", "no_solution"]
        }
      },
      required: ["ticket_id", "reason"]
    }
  },
  {
    name: "send_response",
    description: "Send formatted response to customer via their channel. ALWAYS use this tool to send responses - never respond without calling it.",
    inputSchema: {
      type: "object",
      properties: {
        ticket_id: {
          type: "string",
          description: "Ticket reference"
        },
        message: {
          type: "string",
          description: "Response message"
        },
        channel: {
          type: "string",
          description: "Target channel",
          enum: ["email", "whatsapp", "web_form"]
        }
      },
      required: ["ticket_id", "message", "channel"]
    }
  }
];

class CustomerSuccessMCPServer {
  private server: Server;

  constructor() {
    this.server = new Server(
      {
        name: "customer-success-fte",
        version: "1.0.0",
      },
      {
        capabilities: {
          tools: {},
        },
      }
    );

    this.setupHandlers();
  }

  private setupHandlers() {
    // List available tools
    this.server.setRequestHandler(ListToolsRequestSchema, async () => ({
      tools: TOOLS
    }));

    // Handle tool calls
    this.server.setRequestHandler(CallToolRequestSchema, async (request) => {
      const { name, arguments: args } = request.params;

      try {
        switch (name) {
          case "search_knowledge_base":
            return await this.searchKnowledgeBase(args);
          case "create_ticket":
            return await this.createTicket(args);
          case "get_customer_history":
            return await this.getCustomerHistory(args);
          case "escalate_to_human":
            return await this.escalateToHuman(args);
          case "send_response":
            return await this.sendResponse(args);
          default:
            throw new Error(`Unknown tool: ${name}`);
        }
      } catch (error) {
        return {
          content: [
            {
              type: "text",
              text: `Error: ${error.message}`
            }
          ]
        };
      }
    });
  }

  private async searchKnowledgeBase(args: any) {
    // Call Python prototype
    const result = await PythonShell.run('src/agent/knowledge_search.py', {
      mode: 'json',
      args: [JSON.stringify(args)]
    });

    return {
      content: [
        {
          type: "text",
          text: JSON.stringify(result[0], null, 2)
        }
      ]
    };
  }

  private async createTicket(args: any) {
    // Simulate ticket creation
    const ticketId = `ticket_${Date.now()}`;
    return {
      content: [
        {
          type: "text",
          text: `Ticket created: ${ticketId}\nChannel: ${args.channel}\nPriority: ${args.priority || 'medium'}`
        }
      ]
    };
  }

  private async getCustomerHistory(args: any) {
    // Call Python prototype
    const result = await PythonShell.run('src/agent/conversation_memory.py', {
      mode: 'json',
      args: [JSON.stringify(args)]
    });

    return {
      content: [
        {
          type: "text",
          text: JSON.stringify(result[0], null, 2)
        }
      ]
    };
  }

  private async escalateToHuman(args: any) {
    return {
      content: [
        {
          type: "text",
          text: `Escalated to human support\nTicket: ${args.ticket_id}\nReason: ${args.reason}\nA human agent will follow up shortly.`
        }
      ]
    };
  }

  private async sendResponse(args: any) {
    // Format response for channel
    const formatted = await PythonShell.run('src/agent/response_formatter.py', {
      mode: 'json',
      args: [JSON.stringify(args)]
    });

    return {
      content: [
        {
          type: "text",
          text: `Response sent via ${args.channel}:\n${formatted[0]}`
        }
      ]
    };
  }

  async run() {
    const transport = new StdioServerTransport();
    await this.server.connect(transport);
    console.error("Customer Success MCP Server running on stdio");
  }
}

const server = new CustomerSuccessMCPServer();
server.run().catch(console.error);
```

**Testing the MCP Server:**
```bash
# Install MCP CLI
npm install -g @modelcontextprotocol/cli

# Test server
mcp-test src/mcp_server.ts
```

**Deliverables:**
- Working MCP server in `src/mcp_server.ts`
- Tool definitions documented
- Integration tests

### 1.6 Skill Definitions & Specification (Hour 16)
**Objective:** Crystallize learnings into formal specifications

**Create Specifications:**
1. **specs/customer-success-fte-spec.md** - Complete agent specification
2. **specs/skills-manifest.md** - Skill definitions
3. **specs/edge-cases-handling.md** - Edge case strategies
4. **specs/escalation-rules.md** - Finalized escalation logic
5. **specs/channel-response-templates.md** - Response patterns per channel

**Incubation Completion Checklist:**
- ☐ Working prototype handles queries from any channel
- ☐ Discovery log documents all requirements
- ☐ MCP server with 5+ tools functional
- ☐ Agent skills defined and tested
- ☐ 20+ edge cases documented
- ☐ Escalation rules finalized
- ☐ Channel-specific templates created
- ☐ Performance baseline measured

---

## Phase 2: TRANSITION (Hours 17-20) - From Prototype to Production

### 2.1 Requirements Extraction (Hour 17)
**Objective:** Document everything learned from incubation

**Create specs/transition-checklist.md:**
```markdown
# Transition Checklist

## Discovered Requirements
- [ ] Customer identification must work across email/phone/WhatsApp
- [ ] Responses must be channel-appropriate (length, tone, format)
- [ ] Conversation context must persist across channel switches
- [ ] Sentiment degradation triggers automatic escalation
- [ ] Knowledge base needs vector search for better results
- [ ] Tool execution order matters: create_ticket FIRST, send_response LAST
- [ ] Error handling must be graceful (no crashes visible to customers)

## Working Prompts
### System Prompt
[Paste your refined system prompt from prototype]

### Tool Descriptions
[Paste tool descriptions that worked well]

## Edge Cases Found
| Edge Case | How Handled | Test Case |
|-----------|-------------|-----------|
| Empty message | Return helpful prompt | test_empty_message.py |
| Pricing question | Escalate immediately | test_pricing_escalation.py |
| Angry customer | Sentiment check + escalate | test_negative_sentiment.py |
| WhatsApp emoji | Handle unicode properly | test_emoji_handling.py |

## Performance Baseline
- Average response time: 2.3 seconds
- Accuracy on test set: 82%
- Escalation rate: 18%
```

### 2.2 Code Architecture Mapping (Hour 18)
**Create Production Structure:**
```
production/
├── agent/
│   ├── __init__.py
│   ├── customer_success_agent.py  # OpenAI Agents SDK implementation
│   ├── tools.py                   # @function_tool definitions
│   ├── prompts.py                 # System prompts
│   └── formatters.py              # Channel-specific formatting
├── channels/
│   ├── __init__.py
│   ├── gmail_handler.py           # Gmail API integration
│   ├── whatsapp_handler.py        # Twilio integration
│   └── web_form_handler.py        # FastAPI web form
├── workers/
│   ├── __init__.py
│   ├── message_processor.py       # Kafka consumer + agent runner
│   └── metrics_collector.py       # Background metrics
├── api/
│   ├── __init__.py
│   └── main.py                    # FastAPI app
├── database/
│   ├── schema.sql                 # PostgreSQL schema
│   ├── migrations/
│   └── queries.py                 # Database functions
├── tests/
│   ├── test_agent.py
│   ├── test_channels.py
│   ├── test_tools.py
│   └── test_e2e.py
├── k8s/                           # Kubernetes manifests
├── docker-compose.yml             # Local development
└── requirements.txt
```

### 2.3 MCP → Production Tools Migration (Hours 19-20)
**Convert Each MCP Tool:**

**Before (MCP):**
```typescript
{
  name: "search_knowledge_base",
  description: "Search product documentation",
  inputSchema: {
    type: "object",
    properties: {
      query: { type: "string" }
    }
  }
}
```

**After (OpenAI Agents SDK):**
```python
# production/agent/tools.py
from agents import function_tool
from pydantic import BaseModel, Field
from typing import Optional
import asyncpg

class KnowledgeSearchInput(BaseModel):
    """Input for knowledge base search."""
    query: str = Field(..., description="Customer's question or search term")
    max_results: int = Field(5, ge=1, le=10, description="Maximum results")
    category: Optional[str] = Field(None, description="Filter by category")

@function_tool
async def search_knowledge_base(input: KnowledgeSearchInput) -> str:
    """
    Search product documentation using vector similarity.
    
    Use this when customer asks about:
    - Product features ("How do I...")
    - API integration ("How to connect...")
    - Troubleshooting ("Why isn't...")
    
    Returns formatted results with relevance scores.
    """
    try:
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            # Generate embedding
            embedding = await generate_embedding(input.query)
            
            # Vector search
            results = await conn.fetch("""
                SELECT title, content, category,
                       1 - (embedding <=> $1::vector) as similarity
                FROM knowledge_base
                WHERE ($2::text IS NULL OR category = $2)
                ORDER BY embedding <=> $1::vector
                LIMIT $3
            """, embedding, input.category, input.max_results)
            
            if not results:
                return (
                    "No relevant documentation found. "
                    "Consider escalating or rephrasing the question."
                )
            
            formatted = []
            for r in results:
                formatted.append(
                    f"**{r['title']}** (relevance: {r['similarity']:.2f})\n"
                    f"Category: {r['category']}\n"
                    f"{r['content'][:500]}...\n"
                )
            
            return "\n---\n".join(formatted)
    
    except Exception as e:
        logger.error(f"Knowledge search failed: {e}")
        return (
            "Knowledge base temporarily unavailable. "
            "Please try again or escalate to human support."
        )
```

**Key Differences:**
1. **Input Validation:** Pydantic models with constraints
2. **Error Handling:** Try/catch with graceful fallbacks
3. **Database:** Real PostgreSQL with vector search
4. **Logging:** Structured logging for debugging
5. **Documentation:** LLM-optimized docstrings

### 2.4 Transition Testing (Hour 20)
**Create tests/test_transition.py:**
```python
import pytest
from agent.customer_success_agent import customer_success_agent
from agent.tools import search_knowledge_base, KnowledgeSearchInput

class TestTransitionFromIncubation:
    """Verify production agent behaves like prototype."""
    
    @pytest.mark.asyncio
    async def test_edge_case_empty_message(self):
        """Prototype discovered: empty messages need helpful response."""
        result = await customer_success_agent.run(
            messages=[{"role": "user", "content": ""}],
            context={"channel": "web_form", "customer_id": "test-1"}
        )
        assert "help" in result.output.lower()
    
    @pytest.mark.asyncio
    async def test_pricing_escalation(self):
        """Prototype discovered: pricing questions MUST escalate."""
        result = await customer_success_agent.run(
            messages=[{
                "role": "user",
                "content": "How much does enterprise cost?"
            }],
            context={"channel": "email", "customer_id": "test-2"}
        )
        assert result.escalated == True
        assert "pricing" in result.escalation_reason.lower()
    
    @pytest.mark.asyncio
    async def test_channel_response_length(self):
        """Prototype discovered: WhatsApp needs shorter responses."""
        email_result = await customer_success_agent.run(
            messages=[{
                "role": "user",
                "content": "How do I reset my password?"
            }],
            context={"channel": "email", "customer_id": "test-3"}
        )
        
        whatsapp_result = await customer_success_agent.run(
            messages=[{
                "role": "user",
                "content": "How do I reset my password?"
            }],
            context={"channel": "whatsapp", "customer_id": "test-4"}
        )
        
        # WhatsApp should be significantly shorter
        assert len(whatsapp_result.output) < len(email_result.output) * 0.6
```

**Transition Complete When:**
- ✅ All transition tests pass
- ✅ Prompts extracted to prompts.py
- ✅ Tools have Pydantic validation
- ✅ Error handling in all tools
- ✅ Production folder structure created

---

## Phase 3: SPECIALIZATION (Hours 21-40) - Production Implementation

*(Continued in next section due to length...)*

### 3.1 Database Schema Implementation (Hours 21-23)
### 3.2 Channel Integrations (Hours 24-28)
### 3.3 OpenAI Agent Implementation (Hours 29-32)
### 3.4 Kafka Event Streaming (Hours 33-35)
### 3.5 Kubernetes Deployment (Hours 36-40)

---

## Phase 4: INTEGRATION & TESTING (Hours 41-48)

### 4.1 Multi-Channel E2E Tests (Hours 41-43)
### 4.2 Load Testing (Hours 44-45)
### 4.3 24-Hour Stress Test (Hours 46-48)

---

## Appendix: Quick Reference Commands

### Development
```bash
# Start local environment
docker-compose up -d

# Run tests
pytest tests/ -v

# Test MCP server
mcp-test src/mcp_server.ts

# Run agent locally
python -m agent.customer_success_agent
```

### Deployment
```bash
# Build Docker image
docker build -t customer-success-fte:latest .

# Deploy to Kubernetes
kubectl apply -f k8s/

# Check deployment
kubectl get pods -n customer-success-fte
kubectl logs -f deployment/fte-message-processor
```

### Monitoring
```bash
# View metrics
kubectl port-forward svc/prometheus 9090:9090

# Check Kafka lag
kubectl exec -it kafka-0 -- kafka-consumer-groups --describe --group fte-message-processor

# Database connections
kubectl exec -it postgres-0 -- psql -U fte -c "SELECT count(*) FROM pg_stat_activity;"
```

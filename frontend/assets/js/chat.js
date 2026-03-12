// Check authentication
const token = localStorage.getItem('token');
const user = JSON.parse(localStorage.getItem('user') || '{}');

if (!token) {
  window.location.href = 'login.html';
}

// Add global error handler
window.addEventListener('error', (event) => {
  console.error('🚨 Global JavaScript Error:', event.error);
  console.error('Error details:', event.filename, event.lineno, event.colno);
});

// Add unhandled promise rejection handler
window.addEventListener('unhandledrejection', (event) => {
  console.error('🚨 Unhandled Promise Rejection:', event.reason);
});

// Track page visibility changes
document.addEventListener('visibilitychange', () => {
  console.log('👁️ Page visibility changed:', document.hidden ? 'hidden' : 'visible');
});

// Global form submission preventer for chat page
document.addEventListener('DOMContentLoaded', () => {
  // Prevent all form submissions on this page
  document.addEventListener('submit', (e) => {
    console.log('Global form submission prevented');
    e.preventDefault();
    e.stopPropagation();
    return false;
  });
});

// Prevent multiple socket instances
if (window.chatSocket) {
  console.log("🚨 Socket already exists, disconnecting old one");
  window.chatSocket.disconnect();
}

// Socket functionality with authentication
console.log("🔌 Creating new socket connection");
const socket = io("http://localhost:5001", {
  auth: {
    token: token
  },
  // Optimized connection options
  transports: ['polling'], // Use only polling for stability
  timeout: 30000,
  reconnection: true,
  reconnectionDelay: 1000,
  reconnectionAttempts: 3,
  maxReconnectionAttempts: 3
});

// Store socket globally to prevent multiple instances
window.chatSocket = socket;

// DOM elements - will be initialized after DOM loads
let messageInput, sendBtn, chatMessages, fileInput, attachmentPreview, previewImage, fileName;

// Global variables for attachment
let currentAttachment = null;

// Flag to prevent history loading during active chat
let isActiveChatSession = false;

// Local message storage to persist through reconnections
let localMessages = [];

// Flag to track if we're in an active session (prevent clearing on reconnect)
let hasActiveMessages = false;

// Main Event Listener for medChat Responses
socket.on("bot_response", (response) => {
  console.log("Received medChat response:", response); // Debug log
  hideTypingIndicator();

  // Handle medChat response format
  let messageText, sources = [], responseType = 'medchat';

  if (typeof response === 'string') {
    messageText = response;
  } else if (response && typeof response === 'object') {
    messageText = response.message || response.response || response;
    sources = response.sources || [];
    responseType = response.type || 'medchat';
  } else {
    messageText = response;
  }

  console.log("medChat formatted message:", messageText); // Debug log

  // Format response for medChat
  const formattedResponse = formatResponse(messageText);

  // Add message with sources if available
  addMessage(formattedResponse, "bot", true, sources, responseType);

  messageInput.disabled = false;
  sendBtn.disabled = false;
  messageInput.focus();
});

// Listen for conversation cleared event
socket.on("conversation_cleared", (data) => {
  console.log("🧹 Conversation cleared event received:", data.message);
  console.trace("conversation_cleared event received from server");
  // Don't automatically clear the UI here - let the user action handle it
});

// Listen for message received acknowledgment
socket.on("message_received", (data) => {
  console.log("✅ Message received by server:", data.status);
  // This prevents socket timeout while processing
});

// Listen for connection success
socket.on("connection_success", (data) => {
  console.log("🔗 Connected:", data.message);
  // Re-enable input when connected
  if (messageInput && sendBtn) {
    messageInput.disabled = false;
    sendBtn.disabled = false;
  }
  
  // NEVER show welcome message on reconnection - let existing messages stay
  const existingMessages = chatMessages.querySelectorAll('.message');
  console.log(`📊 Chat has ${existingMessages.length} existing messages`);
  
  // Only show welcome if this is the very first connection and chat is empty
  if (existingMessages.length === 0 && !window.hasShownWelcome) {
    console.log("📝 First connection with empty chat, showing medChat welcome");
    showWelcomeMessage();
    window.hasShownWelcome = true;
  } else {
    console.log("🚫 Not showing welcome (reconnection or has messages)");
  }
});

// Listen for authentication errors
socket.on("error", (data) => {
  console.error("Socket error:", data.message);
  hideTypingIndicator();

  if (data.message === 'Authentication required') {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    window.location.href = 'login.html';
  } else {
    // Show generic error message for other errors
    addMessage("Could not reach server, try again later", "bot");
    messageInput.disabled = false;
    sendBtn.disabled = false;
    messageInput.focus();
  }
});

// Handle connection errors
socket.on("connect_error", (error) => {
  console.error("Connection failed:", error);
  hideTypingIndicator();

  if (error.message === 'Authentication error') {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    window.location.href = 'login.html';
  } else {
    // Show generic error message for connection errors
    addMessage("Could not reach server, try again later", "bot");
    messageInput.disabled = false;
    sendBtn.disabled = false;
    if (messageInput) messageInput.focus();
  }
});

// Handle disconnection
socket.on("disconnect", (reason) => {
  console.error("🔌 Socket disconnected:", reason);
  hideTypingIndicator();

  // Don't show error messages or clear chat on disconnection
  // Just disable input and let reconnection handle it
  messageInput.disabled = true;
  sendBtn.disabled = true;
});

// Handle reconnection attempts
socket.on("reconnect_attempt", (attemptNumber) => {
  console.log(`Reconnection attempt ${attemptNumber}`);
  // Don't add reconnection messages to avoid interfering with chat
});

// Handle successful reconnection
socket.on("reconnect", (attemptNumber) => {
  console.log(`🔗 Reconnected after ${attemptNumber} attempts`);
  // Re-enable input without clearing chat
  messageInput.disabled = false;
  sendBtn.disabled = false;
  if (messageInput) messageInput.focus();
});

// Handle failed reconnection
socket.on("reconnect_failed", () => {
  console.error("Failed to reconnect");
  // Only show error if there are no messages in chat
  const existingMessages = chatMessages.querySelectorAll('.message');
  if (existingMessages.length === 0) {
    addMessage("Could not reach server, try again later", "bot");
  }
});

// Format API response
function formatResponse(rawText) {
  // Enhanced Markdown processing
  let formatted = rawText
    // First handle bold formatting (before paragraph processing)
    .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
    // Handle italic formatting
    .replace(/\*(.*?)\*/g, "<em>$1</em>")
    // Convert #### headers to h4
    .replace(/####\s*(.*?)$/gm, "<h4>$1</h4>")
    // Convert ### headers to h3
    .replace(/###\s*(.*?)$/gm, "<h3>$1</h3>")
    // Convert ## headers to h2
    .replace(/##\s*(.*?)$/gm, "<h2>$1</h2>")
    // Convert # headers to h1
    .replace(/#\s*(.*?)$/gm, "<h1>$1</h1>")
    // Convert double newlines to paragraph breaks
    .replace(/\n\n+/g, "</p><p>")
    // Convert single newlines to line breaks
    .replace(/\n(?!\n)/g, "<br>")
    // Convert bullet points to list items
    .replace(/\* (.*?)(<br>|$)/g, "<li>$1</li>")
    // Wrap consecutive list items in UL
    .replace(/(<li>.*?<\/li>(<br>)?)+/g, (match) => {
      return `<ul>${match.replace(/<br>/g, "")}</ul>`;
    })
    // Wrap content in paragraphs (but not headers)
    .replace(/^(?!<h[1-6]>|<ul>|<\/ul>)(.+)$/gm, "<p>$1</p>")
    // Remove empty paragraphs
    .replace(/<p><\/p>/g, "")
    // Clean up list formatting
    .replace(/<p><ul>/g, "<ul>")
    .replace(/<\/ul><\/p>/g, "</ul>")
    .replace(/<p><li>/g, "<li>")
    .replace(/<\/li><\/p>/g, "</li>")
    // Clean up header formatting
    .replace(/<p><h([1-6])>/g, "<h$1>")
    .replace(/<\/h([1-6])><\/p>/g, "</h$1>");

  return formatted;
}

// --- Chat Functionality ---
document.addEventListener("DOMContentLoaded", () => {
  if (window.chatInitialized) {
    console.log("🚨 Chat already initialized in DOMContentLoaded, skipping");
    return;
  }
  
  console.log("🚀 Initializing chat functionality");
  window.chatInitialized = true;
  
  // Initialize DOM elements
  messageInput = document.getElementById("messageInput");
  sendBtn = document.getElementById("sendBtn");
  chatMessages = document.getElementById("chatMessages");
  fileInput = document.getElementById("fileInput");
  attachmentPreview = document.getElementById("attachmentPreview");
  previewImage = document.getElementById("previewImage");
  fileName = document.getElementById("fileName");

  if (!messageInput || !sendBtn || !chatMessages) {
    console.error("Required DOM elements missing!");
    return;
  }

  console.log("Chat functionality initialized"); // Debug log

  // Add DOM mutation observer to track changes to chat messages
  const observer = new MutationObserver((mutations) => {
    mutations.forEach((mutation) => {
      if (mutation.type === 'childList') {
        if (mutation.removedNodes.length > 0) {
          console.log(`🗑️ DOM MUTATION: ${mutation.removedNodes.length} nodes removed from chat`);
          console.trace("Removed by:");
        }
        if (mutation.addedNodes.length > 0) {
          console.log(`➕ DOM MUTATION: ${mutation.addedNodes.length} nodes added to chat`);
        }
      }
    });
  });

  observer.observe(chatMessages, { childList: true, subtree: true });
  
  // Override innerHTML setter to catch what's clearing the chat
  const originalInnerHTML = Object.getOwnPropertyDescriptor(Element.prototype, 'innerHTML');
  Object.defineProperty(chatMessages, 'innerHTML', {
    set: function(value) {
      console.log("🚨 CHAT MESSAGES innerHTML BEING SET!");
      console.log("New value:", value.substring(0, 200) + "...");
      console.trace("innerHTML set by:");
      originalInnerHTML.set.call(this, value);
    },
    get: function() {
      return originalInnerHTML.get.call(this);
    }
  });
  
  // Override ALL methods that could clear the chat
  const originalRemoveChild = chatMessages.removeChild;
  chatMessages.removeChild = function(child) {
    console.log("🚨 CHAT MESSAGES removeChild called!");
    console.trace("removeChild called by:");
    return originalRemoveChild.call(this, child);
  };
  
  const originalReplaceChildren = chatMessages.replaceChildren;
  if (originalReplaceChildren) {
    chatMessages.replaceChildren = function(...nodes) {
      console.log("🚨 CHAT MESSAGES replaceChildren called!");
      console.trace("replaceChildren called by:");
      return originalReplaceChildren.call(this, ...nodes);
    };
  }
  
  const originalTextContent = Object.getOwnPropertyDescriptor(Element.prototype, 'textContent');
  Object.defineProperty(chatMessages, 'textContent', {
    set: function(value) {
      console.log("🚨 CHAT MESSAGES textContent BEING SET!");
      console.trace("textContent set by:");
      originalTextContent.set.call(this, value);
    },
    get: function() {
      return originalTextContent.get.call(this);
    }
  });
  
  // Also monitor if the entire chatMessages element gets replaced
  const originalParentNode = chatMessages.parentNode;
  const checkInterval = setInterval(() => {
    if (chatMessages.parentNode !== originalParentNode) {
      console.log("🚨 CHAT MESSAGES ELEMENT WAS REPLACED OR REMOVED FROM DOM!");
      console.trace("Element replaced:");
      clearInterval(checkInterval);
    }
  }, 100);

  // Don't show welcome message on page load if we're in a session
  // Just initialize with empty chat - messages will be added as they come
  console.log("🚀 Chat initialized - ready for messages");
  
  // Periodic check to see if messages are disappearing
  let lastMessageCount = 0;
  setInterval(() => {
    const currentMessageCount = chatMessages.children.length;
    if (currentMessageCount < lastMessageCount) {
      console.log(`🚨 MESSAGES DISAPPEARED! Was ${lastMessageCount}, now ${currentMessageCount}`);
      console.log("Current chat HTML:", chatMessages.innerHTML);
    }
    lastMessageCount = currentMessageCount;
  }, 1000);

  // No form submission handling needed since we changed to div

  // Enter key to send message
  messageInput.addEventListener("keypress", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      console.log("Enter key pressed"); // Debug log
      e.preventDefault();
      e.stopPropagation();
      sendMessage();
      return false;
    }
  });

  // Send button click (backup - form submission should handle this)
  sendBtn.addEventListener("click", (e) => {
    console.log("Send button clicked"); // Debug log
    e.preventDefault(); // Prevent any default button behavior
    e.stopPropagation(); // Stop event bubbling
    sendMessage();
    return false;
  });

  // Auto-resize input
  messageInput.addEventListener("input", autoResizeInput);
});

function autoResizeInput() {
  messageInput.style.height = "auto";
  messageInput.style.height = Math.min(messageInput.scrollHeight, 150) + "px";
}

function sendMessage() {
  console.log("🚀 sendMessage() called");

  const message = messageInput.value.trim();
  if ((message === "" && !currentAttachment) || messageInput.disabled) {
    console.log("❌ Message empty or input disabled, returning");
    return;
  }

  console.log(`📤 Sending message: "${message}"`);

  // Mark as active chat session
  isActiveChatSession = true;
  hasActiveMessages = true;

  // Add message to UI immediately (optimistic UI)
  console.log("➕ Adding user message to UI (optimistic)");
  if (currentAttachment) {
    addMessageWithAttachment(message, currentAttachment, "user");
  } else {
    addMessage(message, "user");
  }

  // Prepare message data
  const messageData = {
    text: message,
    attachment: currentAttachment
  };

  console.log("📡 Emitting user_input to server");
  socket.emit("user_input", messageData);

  // Reset input and attachment
  messageInput.value = "";
  messageInput.style.height = "auto";
  messageInput.disabled = true;
  sendBtn.disabled = true;
  removeAttachment();

  console.log("⏳ Showing typing indicator");
  showTypingIndicator();
  
  console.log("✅ sendMessage() completed");
}

// Clear conversation function
function clearConversation() {
  console.log("🗑️ clearConversation() called - USER INITIATED");
  console.trace("clearConversation called from:");

  socket.emit("clear_conversation");

  // Reset active chat session flag
  isActiveChatSession = false;
  
  // Clear local messages
  localMessages = [];
  hasActiveMessages = false;

  // Force clear and show welcome message (user initiated)
  console.log("🔄 FORCE CLEARING CHAT - User clicked New Chat button");
  chatMessages.innerHTML = `
    <div class="message bot">
      <p>Hello! 😊 I'm Dr. medChat, your AI medical assistant powered by advanced medical knowledge. I can help you with:</p>
      <ul style="margin: 0.75rem 0; padding-left: 1.5rem;">
        <li>🩺 Comprehensive symptom assessment with intelligent follow-up questions</li>
        <li>📋 Medical condition information from specialized medical databases</li>
        <li>💊 Age-appropriate health guidance and recommendations</li>
        <li>🔍 Evidence-based medical references and sources</li>
        <li>📊 Vital signs interpretation and guidance</li>
      </ul>
      <p>Just tell me how you're feeling, and I'll guide you through a proper medical assessment!</p>
      <div class="welcome-note">
        <small>⚠️ Important: This is for informational purposes only. Always consult a healthcare professional for proper diagnosis and treatment.</small>
      </div>
    </div>
  `;
}

// Show welcome message
function showWelcomeMessage() {
  console.log("🔄 WELCOME MESSAGE CALLED - Checking if chat has messages"); // Debug log
  console.trace("Welcome message called from:"); // Show stack trace
  
  // Check if chat already has ANY messages (be very protective)
  const existingMessages = chatMessages.querySelectorAll('.message');
  const hasAnyMessages = existingMessages.length > 0;
  
  if (hasAnyMessages) {
    console.log("🚫 PREVENTED CHAT CLEARING - Chat has messages, not showing welcome");
    return;
  }
  
  console.log("✅ Showing medChat welcome message - chat is empty");
  chatMessages.innerHTML = `
    <div class="message bot">
      <p>Hello! 😊 I'm Dr. medChat, your AI medical assistant powered by advanced medical knowledge. I can help you with:</p>
      <ul style="margin: 0.75rem 0; padding-left: 1.5rem;">
        <li>🩺 Comprehensive symptom assessment with intelligent follow-up questions</li>
        <li>📋 Medical condition information from specialized medical databases</li>
        <li>💊 Age-appropriate health guidance and recommendations</li>
        <li>🔍 Evidence-based medical references and sources</li>
        <li>📊 Vital signs interpretation and guidance</li>
      </ul>
      <p>Just tell me how you're feeling, and I'll guide you through a proper medical assessment!</p>
      <div class="welcome-note">
        <small>⚠️ Important: This is for informational purposes only. Always consult a healthcare professional for proper diagnosis and treatment.</small>
      </div>
    </div>
  `;
}

// Attachment functions
function triggerFileUpload() {
  if (fileInput) fileInput.click();
}

function handleFileSelect(event) {
  const file = event.target.files[0];
  if (!file) return;

  // Validate file type
  if (!file.type.startsWith('image/')) {
    alert('Please select an image file.');
    return;
  }

  // Validate file size (max 5MB)
  if (file.size > 5 * 1024 * 1024) {
    alert('File size must be less than 5MB.');
    return;
  }

  const reader = new FileReader();
  reader.onload = function (e) {
    currentAttachment = {
      name: file.name,
      type: file.type,
      data: e.target.result,
      size: file.size
    };

    showAttachmentPreview();
  };
  reader.readAsDataURL(file);
}

function showAttachmentPreview() {
  if (!currentAttachment || !attachmentPreview) return;

  if (previewImage) previewImage.src = currentAttachment.data;
  if (fileName) fileName.textContent = currentAttachment.name;
  attachmentPreview.style.display = 'block';
}

function removeAttachment() {
  currentAttachment = null;
  if (attachmentPreview) attachmentPreview.style.display = 'none';
  if (fileInput) fileInput.value = '';
}

function addMessage(content, sender, isHTML = false, sources = [], responseType = 'unknown') {
  console.log(`📝 Adding message: ${sender} - ${content.substring(0, 100)}...`); // Debug log

  const messageDiv = document.createElement("div");
  messageDiv.className = `message ${sender}`;
  messageDiv.setAttribute('data-timestamp', Date.now()); // Add timestamp for debugging

  if (isHTML) {
    messageDiv.innerHTML = content;
  } else {
    const p = document.createElement("p");
    p.textContent = content;
    messageDiv.appendChild(p);
  }

  // Add sources if available (for medical chatbot responses)
  if (sources && sources.length > 0) {
    const sourcesDiv = document.createElement("div");
    sourcesDiv.className = "message-sources";
    sourcesDiv.style.cssText = `
      margin-top: 0.75rem;
      padding: 0.75rem;
      background: #f8fafc;
      border-left: 3px solid #2563eb;
      border-radius: 0 6px 6px 0;
      font-size: 0.85rem;
    `;

    const sourcesTitle = document.createElement("div");
    sourcesTitle.style.cssText = "font-weight: 600; color: #2563eb; margin-bottom: 0.5rem;";
    sourcesTitle.innerHTML = "📚 Medical References:";
    sourcesDiv.appendChild(sourcesTitle);

    const sourcesList = document.createElement("div");
    sourcesList.style.cssText = "color: #64748b;";
    sourcesList.innerHTML = sources.map(source => `• ${source}`).join('<br>');
    sourcesDiv.appendChild(sourcesList);

    messageDiv.appendChild(sourcesDiv);
  }

  // Add response type indicator for debugging (can be removed in production)
  if (responseType && responseType !== 'unknown') {
    const typeIndicator = document.createElement("div");
    typeIndicator.className = "response-type-indicator";
    typeIndicator.style.cssText = `
      margin-top: 0.5rem;
      font-size: 0.75rem;
      color: #9ca3af;
      text-align: right;
    `;

    const typeText = responseType === 'medical_chatbot' ? '�e Medical AI' :
      responseType === 'azure_openai' ? '🤖 General AI' :
        '❓ Unknown';
    typeIndicator.innerHTML = typeText;
    messageDiv.appendChild(typeIndicator);
  }

  chatMessages.appendChild(messageDiv);
  console.log(`✅ Message added to DOM. Total messages: ${chatMessages.children.length}`); // Debug log

  // Check if message is still there after a short delay
  setTimeout(() => {
    const stillThere = document.querySelector(`[data-timestamp="${messageDiv.getAttribute('data-timestamp')}"]`);
    if (stillThere) {
      console.log(`✅ Message still in DOM after 1 second`);
    } else {
      console.log(`❌ Message DISAPPEARED from DOM after 1 second!`);
    }
  }, 1000);

  applyMessageAnimation(messageDiv);
  scrollToBottom();
}

function addMessageWithAttachment(text, attachment, sender) {
  const messageDiv = document.createElement("div");
  messageDiv.className = `message ${sender}`;

  let content = '';
  if (text) {
    content += `<p>${text}</p>`;
  }

  if (attachment) {
    content += `<img src="${attachment.data}" alt="${attachment.name}" class="attachment-image" style="max-width: 200px; border-radius: 8px; margin-top: 0.5rem;">`;
  }

  messageDiv.innerHTML = content;
  chatMessages.appendChild(messageDiv);
  applyMessageAnimation(messageDiv);
  scrollToBottom();
}

function applyMessageAnimation(element) {
  element.style.opacity = "0";
  element.style.transform = "translateY(20px)";

  setTimeout(() => {
    element.style.transition = "opacity 0.3s ease, transform 0.3s ease";
    element.style.opacity = "1";
    element.style.transform = "translateY(0)";
  }, 100);
}

function scrollToBottom() {
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function showTypingIndicator() {
  const typingDiv = document.createElement("div");
  typingDiv.className = "message bot typing-indicator";
  typingDiv.id = "typingIndicator";
  typingDiv.innerHTML = `
    <div style="display: flex; align-items: center; gap: 0.5rem;">
      <div class="typing-dots">
        <span></span>
        <span></span>
        <span></span>
      </div>
      <span style="font-size: 0.9rem; opacity: 0.7;">medChat is typing...</span>
    </div>
  `;

  chatMessages.appendChild(typingDiv);
  scrollToBottom();
}

function hideTypingIndicator() {
  const typingIndicator = document.getElementById("typingIndicator");
  if (typingIndicator) typingIndicator.remove();
}

// Sidebar functionality
function toggleSidebar() {
  const sidebar = document.getElementById('sidebar');
  const overlay = document.getElementById('sidebarOverlay');

  if (sidebar && overlay) {
    sidebar.classList.toggle('active');
    overlay.classList.toggle('active');
  }
}

// Logout function
function logout() {
  localStorage.removeItem('token');
  localStorage.removeItem('user');
  socket.disconnect();
  window.location.href = 'login.html';
}

// Load conversation history from server
async function loadConversationHistory() {
  console.log("📚 loadConversationHistory() called - DISABLED FOR DEBUGGING");
  console.trace("Called from:");

  // Temporarily disabled to prevent chat clearing
  console.log("🚫 History loading is disabled to prevent chat clearing");
  return;
}

// Update user info in sidebar
document.addEventListener('DOMContentLoaded', () => {
  if (user.name) {
    // Update any user display elements if they exist
    const userNameElements = document.querySelectorAll('.user-name');
    userNameElements.forEach(el => el.textContent = user.name);

    // Show user initials in avatar
    const userAvatarElements = document.querySelectorAll('.user-avatar');
    userAvatarElements.forEach(el => {
      el.textContent = user.name ? user.name.charAt(0).toUpperCase() : 'U';
    });
  }
});
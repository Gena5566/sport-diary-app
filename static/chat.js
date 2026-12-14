const CHAT_API = '/api/v1/ai-coach/chat';

const conversationList = document.getElementById('conversationList');
const messageList = document.getElementById('messageList');
const chatStatus = document.getElementById('chatStatus');
const chatForm = document.getElementById('chatForm');
const chatInput = document.getElementById('chatInput');
const sendButton = document.getElementById('sendButton');
const newConversationButton = document.getElementById('newConversationButton');
const loadOlderButton = document.getElementById('loadOlderButton');
const chatScrollControls = document.getElementById('chatScrollControls');
const scrollToTopButton = document.getElementById('scrollToTopButton');
const scrollToBottomButton = document.getElementById('scrollToBottomButton');

let activeConversationId = null;
let hasOlderMessages = false;
let isSending = false;

function updateChatScrollControls() {
    const isScrollable = messageList.scrollHeight > messageList.clientHeight + 1;
    chatScrollControls.hidden = !isScrollable;
    scrollToTopButton.hidden = !isScrollable || messageList.scrollTop <= 1;
    scrollToBottomButton.hidden = !isScrollable
        || messageList.scrollTop + messageList.clientHeight
            >= messageList.scrollHeight - 1;
}

function jumpToMessageListEdge(edge) {
    const previousScrollBehavior = messageList.style.scrollBehavior;
    messageList.style.scrollBehavior = 'auto';
    messageList.scrollTop = edge === 'top'
        ? 0
        : Math.max(0, messageList.scrollHeight - messageList.clientHeight);
    messageList.style.scrollBehavior = previousScrollBehavior;
    updateChatScrollControls();
}

function csrfToken() {
    const match = document.cookie.match(/(?:^|;\s*)csrf_token=([^;]*)/);
    return match ? decodeURIComponent(match[1]) : '';
}

async function request(path, options = {}) {
    const method = options.method || 'GET';
    const headers = { ...(options.headers || {}) };
    if (method !== 'GET') {
        headers['X-CSRF-Token'] = csrfToken();
    }
    if (options.body) {
        headers['Content-Type'] = 'application/json';
    }

    const response = await fetch(path, {
        ...options,
        method,
        headers,
        credentials: 'same-origin',
    });
    if (!response.ok) {
        let detail = response.status === 500
            ? 'Внутренняя ошибка сервера. Проверьте миграции базы данных и логи приложения.'
            : `Ошибка запроса (${response.status}).`;
        try {
            const body = await response.json();
            if (typeof body.detail === 'string') detail = body.detail;
        } catch {
            // Keep the HTTP status message when the server did not return JSON.
        }
        const error = new Error(detail);
        error.status = response.status;
        throw error;
    }
    return response.json();
}

function setStatus(message, isError = false) {
    chatStatus.textContent = message;
    chatStatus.classList.toggle('error', isError);
}

function renderMessage(message, prepend = false) {
    const item = document.createElement('article');
    item.className = `chat-message ${message.role === 'assistant' ? 'assistant' : 'user'}`;
    if (message.id != null) item.dataset.messageId = message.id;

    const author = document.createElement('span');
    author.className = 'chat-message-author';
    author.textContent = message.role === 'assistant' ? 'AI Coach' : 'Вы';

    const content = document.createElement('p');
    content.className = 'chat-message-content';
    content.textContent = message.content;

    const timestamp = document.createElement('time');
    timestamp.className = 'chat-message-time';
    timestamp.dateTime = message.created_at;
    const date = new Date(message.created_at);
    timestamp.textContent = Number.isNaN(date.getTime())
        ? ''
        : date.toLocaleString(
            window.AppI18n?.locale() || 'ru-RU',
            {
                dateStyle: 'short',
                timeStyle: 'short',
                timeZone: window.AppTimeZone || 'Europe/Kyiv',
            }
        );

    item.append(author, content, timestamp);
    if (prepend) {
        messageList.prepend(item);
    } else {
        messageList.append(item);
    }
    updateChatScrollControls();
    return item;
}

function renderConversation(conversation) {
    const row = document.createElement('div');
    row.className = 'chat-conversation-row';
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'chat-conversation-button';
    button.classList.toggle(
        'active',
        conversation.id === activeConversationId,
    );
    button.textContent = conversation.title;
    button.addEventListener('click', () => loadConversation(conversation.id));
    const deleteButton = document.createElement('button');
    deleteButton.type = 'button';
    deleteButton.className = 'chat-delete-conversation';
    deleteButton.textContent = '×';
    deleteButton.setAttribute('aria-label', `Удалить диалог: ${conversation.title}`);
    deleteButton.title = 'Удалить диалог';
    deleteButton.addEventListener('click', () => deleteConversation(conversation));
    row.append(button, deleteButton);
    conversationList.append(row);
}

async function refreshConversations() {
    const conversations = await request(`${CHAT_API}/conversations`);
    conversationList.replaceChildren();
    for (const conversation of conversations) renderConversation(conversation);
    return conversations;
}

async function loadConversation(conversationId) {
    activeConversationId = conversationId;
    messageList.replaceChildren();
    updateChatScrollControls();
    loadOlderButton.hidden = true;
    setStatus('Загружаю историю…');

    try {
        const page = await request(
            `${CHAT_API}/conversations/${conversationId}/messages?limit=100`,
        );
        for (const message of page.messages) renderMessage(message);
        hasOlderMessages = page.has_more;
        loadOlderButton.hidden = !hasOlderMessages;
        setStatus(page.messages.length ? '' : 'Начните новый разговор.');
        await refreshConversations();
        chatInput.focus();
        messageList.scrollTop = messageList.scrollHeight;
        updateChatScrollControls();
    } catch (error) {
        setStatus(error.message, true);
    }
}

async function loadOlderMessages() {
    const firstMessage = messageList.querySelector('.chat-message');
    if (!firstMessage || !hasOlderMessages) return;
    const beforeId = firstMessage.dataset.messageId;
    if (!beforeId) return;

    const previousHeight = messageList.scrollHeight;
    try {
        const page = await request(
            `${CHAT_API}/conversations/${activeConversationId}/messages`
                + `?limit=100&before_id=${encodeURIComponent(beforeId)}`,
        );
        for (const message of [...page.messages].reverse()) {
            renderMessage(message, true);
            messageList.firstElementChild.dataset.messageId = message.id;
        }
        hasOlderMessages = page.has_more;
        loadOlderButton.hidden = !hasOlderMessages;
        messageList.scrollTop = messageList.scrollHeight - previousHeight;
        updateChatScrollControls();
        setStatus('');
    } catch (error) {
        setStatus(error.message, true);
    }
}

async function createConversation() {
    try {
        const conversation = await request(`${CHAT_API}/conversations`, {
            method: 'POST',
            body: JSON.stringify({}),
        });
        activeConversationId = conversation.id;
        await refreshConversations();
        await loadConversation(conversation.id);
        chatInput.focus();
    } catch (error) {
        setStatus(error.message, true);
    }
}

async function deleteConversation(conversation) {
    if (!window.confirm(`Удалить диалог «${conversation.title}» и всю его историю?`)) {
        return;
    }
    try {
        await request(`${CHAT_API}/conversations/${conversation.id}`, {
            method: 'DELETE',
        });
        if (activeConversationId === conversation.id) {
            activeConversationId = null;
            messageList.replaceChildren();
            updateChatScrollControls();
        }
        const remaining = await refreshConversations();
        if (activeConversationId == null && remaining.length) {
            await loadConversation(remaining[0].id);
        } else {
            setStatus('Диалог удалён.');
        }
    } catch (error) {
        setStatus(error.message, true);
    }
}

chatForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    const content = chatInput.value.trim();
    if (!content || isSending) return;

    if (!activeConversationId) {
        try {
            const conversation = await request(`${CHAT_API}/conversations`, {
                method: 'POST',
                body: JSON.stringify({}),
            });
            activeConversationId = conversation.id;
            await refreshConversations();
        } catch (error) {
            setStatus(error.message, true);
            return;
        }
    }

    isSending = true;
    sendButton.disabled = true;
    chatInput.disabled = true;
    const optimisticMessage = {
        role: 'user',
        content,
        created_at: new Date().toISOString(),
    };
    const optimisticItem = renderMessage(optimisticMessage);
    const conversationId = activeConversationId;
    messageList.scrollTop = messageList.scrollHeight;
    updateChatScrollControls();
    chatInput.value = '';
    setStatus('AI Coach готовит ответ…');

    try {
        const result = await request(
            `${CHAT_API}/conversations/${conversationId}/messages`,
            {
                method: 'POST',
                body: JSON.stringify({ content }),
            },
        );
        if (activeConversationId === conversationId) {
            renderMessage(result.message);
        }
        await refreshConversations();
        if (activeConversationId === conversationId) {
            setStatus('');
            messageList.scrollTop = messageList.scrollHeight;
            updateChatScrollControls();
        }
    } catch (error) {
        if (activeConversationId === conversationId) {
            if ([404, 422, 507].includes(error.status)) {
                optimisticItem.remove();
                updateChatScrollControls();
            }
            setStatus(error.message, true);
        }
    } finally {
        isSending = false;
        sendButton.disabled = false;
        chatInput.disabled = false;
        chatInput.focus();
    }
});

newConversationButton.addEventListener('click', createConversation);
loadOlderButton.addEventListener('click', loadOlderMessages);
scrollToTopButton.addEventListener(
    'click',
    () => jumpToMessageListEdge('top'),
);
scrollToBottomButton.addEventListener(
    'click',
    () => jumpToMessageListEdge('bottom'),
);
messageList.addEventListener('scroll', updateChatScrollControls);
window.addEventListener('resize', updateChatScrollControls);
if (typeof ResizeObserver !== 'undefined') {
    new ResizeObserver(updateChatScrollControls).observe(messageList);
}

async function initializeChat() {
    try {
        const user = await window.AppI18n.loadUserLanguage();
        if (!user) {
            setStatus('Войдите в аккаунт, чтобы открыть AI Coach.', true);
            return;
        }
        window.AppTimeZone = user.timezone || 'Europe/Kyiv';
        const conversations = await refreshConversations();
        if (conversations.length) {
            await loadConversation(conversations[0].id);
        } else {
            setStatus('Создайте диалог и задайте вопрос AI-тренеру.');
        }
    } catch (error) {
        setStatus(error.message, true);
    }
}

initializeChat();

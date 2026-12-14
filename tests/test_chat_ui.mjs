import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { JSDOM } from 'jsdom';

const CHAT_HTML = readFileSync(
    new URL('../static/chat.html', import.meta.url),
    'utf8'
);
const CHAT_SOURCE = readFileSync(
    new URL('../static/chat.js', import.meta.url),
    'utf8'
);

test('AI Coach chat controls jump to the beginning and end of the conversation', async () => {
    const dom = new JSDOM(CHAT_HTML, {
        runScripts: 'outside-only',
        url: 'https://sport-diary.example/chat.html',
    });
    const { window } = dom;
    const messageList = window.document.getElementById('messageList');
    Object.defineProperties(messageList, {
        clientHeight: { configurable: true, value: 200 },
        scrollHeight: { configurable: true, value: 600 },
    });
    window.AppI18n = {
        loadUserLanguage: async () => ({ id: 1, timezone: 'UTC' }),
        locale: () => 'en-US',
    };
    window.fetch = async url => {
        if (String(url).endsWith('/conversations')) {
            return {
                ok: true,
                json: async () => [{ id: 1, title: 'Training' }],
            };
        }
        return {
            ok: true,
            json: async () => ({
                messages: [{
                    id: 1,
                    role: 'assistant',
                    content: 'Conversation start',
                    created_at: '2026-12-14T12:00:00Z',
                }],
                has_more: false,
            }),
        };
    };

    window.eval(CHAT_SOURCE);
    await new Promise(resolve => window.setTimeout(resolve, 0));

    const controls = window.document.getElementById('chatScrollControls');
    const topButton = window.document.getElementById('scrollToTopButton');
    const bottomButton = window.document.getElementById('scrollToBottomButton');
    assert.equal(controls.hidden, false);
    assert.equal(messageList.scrollTop, 600);
    assert.equal(topButton.hidden, false);
    assert.equal(bottomButton.hidden, true);

    topButton.click();
    assert.equal(messageList.scrollTop, 0);
    assert.equal(topButton.hidden, true);
    assert.equal(bottomButton.hidden, false);

    bottomButton.click();
    assert.equal(messageList.scrollTop, 400);
    assert.equal(topButton.hidden, false);
    assert.equal(bottomButton.hidden, true);

    dom.window.close();
});

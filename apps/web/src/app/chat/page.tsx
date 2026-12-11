"use client";

import { useEffect, useRef, useState } from "react";
import { formatTime } from "@/features/chat/domain/chat.service";
import { useChat } from "@/features/chat/infrastructure/hooks/useChat";
import { Card, CardHeader, Pill } from "@/shared/infrastructure/components/ui";
import styles from "./ChatPage.module.css";

export default function ChatPage() {
  const { messages, sending, error, sendMessage, clearMessages } = useChat();
  const [inputText, setInputText] = useState("");
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputText.trim() || sending) return;
    sendMessage(inputText);
    setInputText("");
  };

  return (
    <div>
      <div className={styles.pageHeader}>
        <div>
          <h1 className="page-title">AI Financial Assistant</h1>
          <p className="page-subtitle">
            Natural language interface for your financial insights and expenses
          </p>
        </div>
        <button
          type="button"
          onClick={clearMessages}
          className={styles.resetBtn}
          aria-label="Clear chat conversation"
        >
          <svg
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
            <path d="M3 3v5h5" />
          </svg>
          Reset Chat
        </button>
      </div>

      <div role="region" aria-label="AI Chat Session">
        <Card className={styles.chatCard}>
          <CardHeader
            title="CashBuffer AI"
            className={styles.chatCardHeader}
            action={<Pill trend="up">Ready</Pill>}
          />

          <div className={styles.messages} aria-live="polite">
            {messages.map((msg) => {
              const isUser = msg.sender === "user";
              return (
                <div
                  key={msg.id}
                  className={`${styles.bubble} ${isUser ? styles.bubbleUser : styles.bubbleAssistant}`}
                >
                  <div>{msg.text}</div>

                  {msg.actionsExecuted && msg.actionsExecuted.length > 0 && (
                    <div className={styles.actionsRow}>
                      {msg.actionsExecuted.map((action, idx) => (
                        <Pill
                          key={idx}
                          tone={isUser ? "light" : "dark"}
                          className={styles.actionPill}
                        >
                          {action}
                        </Pill>
                      ))}
                    </div>
                  )}

                  <div className={styles.bubbleMeta}>
                    <span>{isUser ? "You" : "CashBuffer AI"}</span>
                    <span>{formatTime(msg.timestamp)}</span>
                  </div>
                </div>
              );
            })}

            {sending && (
              <div
                className={`${styles.bubble} ${styles.bubbleAssistant}`}
                aria-label="Assistant is thinking"
              >
                <span className={styles.thinkingText}>
                  Analyzing and preparing response...
                </span>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {error && (
            <div role="alert" className={styles.errorBanner}>
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className={styles.inputBar}>
            <label htmlFor="chat-input" className="sr-only">
              Message the AI Financial Assistant
            </label>
            <div className={styles.inputPill}>
              <input
                id="chat-input"
                type="text"
                className={styles.inputField}
                placeholder="Ask e.g. 'What is my buffer balance?' or 'Show my highest expense'"
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                disabled={sending}
                autoComplete="off"
                required
              />
              <button
                type="submit"
                className={styles.sendBtn}
                disabled={sending}
                aria-label="Send message to assistant"
              >
                {sending ? "..." : "Send"}
              </button>
            </div>
          </form>
        </Card>
      </div>
    </div>
  );
}

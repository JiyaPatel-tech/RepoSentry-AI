import { useEffect, useState } from "react";
import { apiRequest } from "./api";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

const DASHBOARD_STYLES = `
  .rs-app {
    display: flex;
    flex-direction: column;
    height: 100vh;
    background-color: var(--rs-ivory, #faf7f2);
    color: var(--rs-ink, #1c1b19);
    font-family: var(--rs-font-sans, "Inter", system-ui, sans-serif);
    overflow: hidden;
  }

  .rs-loading-screen {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    height: 100vh;
    background: var(--rs-ivory, #faf7f2);
    color: var(--rs-stone-text, #6e6a61);
    font-family: var(--rs-font-sans, "Inter", system-ui, sans-serif);
  }

  /* Top Navigation Bar */
  .rs-topbar {
    height: 54px;
    background: #fdfbf7;
    border-bottom: 1px solid var(--rs-stone-border, #e5e1d8);
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0 18px;
    flex-shrink: 0;
  }

  .rs-topbar-left,
  .rs-topbar-right {
    display: flex;
    align-items: center;
    gap: 12px;
  }

  .rs-brand {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .rs-brand-shield {
    width: 20px;
    height: 20px;
    color: var(--rs-orange, #c85a32);
  }

  .rs-brand-name {
    font-weight: 700;
    font-size: 15px;
    letter-spacing: -0.02em;
    color: var(--rs-ink, #1c1b19);
  }

  .rs-divider {
    width: 1px;
    height: 18px;
    background: var(--rs-stone-border, #e5e1d8);
  }

  .rs-repo-context {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 13px;
    color: var(--rs-stone-text, #6e6a61);
  }

  .rs-repo-slug {
    color: var(--rs-ink, #1c1b19);
    font-weight: 500;
  }

  .rs-dot-sep {
    color: #b4afa4;
  }

  .rs-branch-pill {
    background: var(--rs-stone-pill, #efece6);
    color: var(--rs-stone-text, #6e6a61);
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 11px;
    font-family: "JetBrains Mono", ui-monospace, SFMono-Regular, monospace;
  }

  /* Center Tabs */
  .rs-nav-tabs {
    display: flex;
    align-items: center;
    gap: 24px;
    height: 100%;
  }

  .rs-nav-tab {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    height: 100%;
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    color: var(--rs-stone-text, #6e6a61);
    font-size: 13px;
    font-weight: 500;
    cursor: pointer;
    padding: 0 2px;
    transition: color 0.15s ease, border-color 0.15s ease;
  }

  .rs-nav-tab:hover {
    color: var(--rs-ink, #1c1b19);
  }

  .rs-nav-tab.active {
    color: var(--rs-ink, #1c1b19);
    font-weight: 600;
    border-bottom-color: var(--rs-orange, #c85a32);
  }

  .rs-text-btn {
    background: transparent;
    border: none;
    color: var(--rs-stone-text, #6e6a61);
    font-size: 13px;
    cursor: pointer;
    padding: 4px 6px;
    border-radius: 6px;
  }

  .rs-text-btn:hover {
    color: var(--rs-ink, #1c1b19);
    background: var(--rs-stone-pill, #efece6);
  }

  .rs-avatar-sm {
    width: 28px;
    height: 28px;
    border-radius: 50%;
    background: var(--rs-stone-active, #eae6df);
    color: var(--rs-ink, #1c1b19);
    font-size: 12px;
    font-weight: 600;
    display: flex;
    align-items: center;
    justify-content: center;
    border: 1px solid var(--rs-stone-border, #e5e1d8);
  }

  .rs-icon-btn {
    background: transparent;
    border: none;
    color: var(--rs-stone-text, #6e6a61);
    font-size: 16px;
    cursor: pointer;
    padding: 2px 6px;
    border-radius: 4px;
  }

  .rs-icon-btn:hover {
    background: var(--rs-stone-pill, #efece6);
    color: var(--rs-ink, #1c1b19);
  }

  /* Workspace Split */
  .rs-workspace {
    display: flex;
    flex: 1;
    overflow: hidden;
  }

  /* Left Collapsible History Rail */
  .rs-sidebar {
    width: 248px;
    flex-shrink: 0;
    background: var(--rs-ivory, #faf7f2);
    border-right: 1px solid var(--rs-stone-border, #e5e1d8);
    display: flex;
    flex-direction: column;
    padding: 14px 12px;
  }

  .rs-sidebar-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 11px;
    font-weight: 600;
    color: var(--rs-stone-text, #6e6a61);
    text-transform: uppercase;
    letter-spacing: 0.04em;
    margin-bottom: 10px;
  }

  .rs-new-inv-btn {
    width: 100%;
    padding: 8px 12px;
    background: var(--rs-white, #ffffff);
    border: 1px solid var(--rs-stone-border, #e5e1d8);
    border-radius: 8px;
    color: var(--rs-ink, #1c1b19);
    font-size: 13px;
    font-weight: 500;
    cursor: pointer;
    text-align: left;
    margin-bottom: 18px;
    transition: border-color 0.15s ease;
  }

  .rs-new-inv-btn:hover {
    border-color: #c9c3b6;
  }

  .rs-history-section {
    flex: 1;
    overflow-y: auto;
    overflow-x: hidden;
  }

  .rs-history-label {
    font-size: 11px;
    font-weight: 600;
    color: var(--rs-stone-text, #6e6a61);
    margin-bottom: 8px;
    padding-left: 6px;
  }

  .rs-history-list {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 1px;
  }

  .rs-history-row {
    position: relative;
  }

  .rs-history-item-wrap {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 4px;
    padding: 4px 6px 4px 10px;
    border-radius: 7px;
    color: var(--rs-stone-text, #6e6a61);
    font-size: 12.5px;
    line-height: 1.3;
    cursor: pointer;
    transition: background 0.15s ease, color 0.15s ease;
  }

  .rs-history-item-wrap:hover {
    background: var(--rs-stone-pill, #efece6);
    color: var(--rs-ink, #1c1b19);
  }

  .rs-history-item-wrap.active {
    background: var(--rs-stone-active, #eae6df);
    color: var(--rs-ink, #1c1b19);
    font-weight: 500;
  }

  .rs-history-text {
    flex: 1;
    min-width: 0;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .rs-dots-btn {
    width: 20px;
    height: 20px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: transparent;
    border: none;
    color: var(--rs-ink, #1c1b19);
    font-size: 14px;
    line-height: 1;
    border-radius: 50%;
    cursor: pointer;
    opacity: 0;
    flex-shrink: 0;
    padding: 0;
    transition: opacity 0.15s ease, background 0.15s ease;
  }

  .rs-history-item-wrap:hover .rs-dots-btn,
  .rs-history-item-wrap.active .rs-dots-btn,
  .rs-dots-btn:focus {
    opacity: 1;
  }

  .rs-dots-btn:hover {
    background: rgba(28, 27, 25, 0.08);
  }

  .rs-history-menu {
    position: absolute;
    top: 28px;
    right: 6px;
    z-index: 30;
    min-width: 110px;
    background: var(--rs-white, #ffffff);
    border: 1px solid var(--rs-stone-border, #e5e1d8);
    border-radius: 8px;
    padding: 4px;
    box-shadow: 0 6px 18px rgba(28, 27, 25, 0.08);
  }

  .rs-history-menu-item {
    width: 100%;
    text-align: left;
    background: transparent;
    border: none;
    border-radius: 5px;
    padding: 6px 10px;
    font-size: 12.5px;
    cursor: pointer;
  }

  .rs-history-menu-item.danger {
    color: var(--rs-orange, #c85a32);
  }

  .rs-history-menu-item.danger:hover {
    background: var(--rs-orange-soft, #f9ebe4);
  }

  .rs-sidebar-footer {
    display: flex;
    align-items: center;
    gap: 7px;
    padding-top: 12px;
    border-top: 1px solid var(--rs-stone-border, #e5e1d8);
    font-size: 11.5px;
    color: var(--rs-stone-text, #6e6a61);
  }

  .rs-status-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--rs-olive, #6b7b54);
  }

  /* Main Area */
  .rs-main {
    flex: 1;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
  }

  /* Chat Stream Layout */
  .rs-chat-container {
    display: flex;
    flex-direction: column;
    height: 100%;
  }

  .rs-chat-scroll {
    flex: 1;
    width: 100%;
    overflow-y: auto;
    padding: 28px 32px 24px;
  }

  .rs-chat-inner {
    max-width: 880px;
    width: 100%;
    margin: 0 auto;
  }

  .rs-inv-header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 16px;
    margin-bottom: 24px;
  }

  .rs-inv-title {
    font-family: var(--rs-font-serif, "Newsreader", Georgia, serif);
    font-size: 24px;
    font-weight: 600;
    color: var(--rs-ink, #1c1b19);
    margin: 0 0 4px 0;
    line-height: 1.25;
  }

  .rs-inv-subtitle {
    font-size: 13px;
    color: var(--rs-stone-text, #6e6a61);
    margin: 0;
  }

  .rs-empty-chat {
    text-align: center;
    padding: 80px 20px;
  }

  /* Message Rows */
  .rs-msg-row {
    display: flex;
    align-items: flex-start;
    gap: 12px;
    margin-bottom: 22px;
  }

  .rs-avatar-dev {
    width: 28px;
    height: 28px;
    border-radius: 50%;
    background: var(--rs-stone-active, #eae6df);
    color: var(--rs-ink, #1c1b19);
    font-size: 11px;
    font-weight: 600;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }

  .rs-user-bubble {
    flex: 1;
    background: var(--rs-white, #ffffff);
    border: 1px solid var(--rs-stone-border, #e5e1d8);
    border-radius: 10px;
    padding: 13px 16px;
    font-size: 14px;
    line-height: 1.5;
    color: var(--rs-ink, #1c1b19);
  }

  .rs-ai-avatar {
    width: 28px;
    height: 28px;
    display: flex;
    align-items: center;
    justify-content: center;
    color: var(--rs-orange, #c85a32);
    flex-shrink: 0;
  }

  .rs-ai-avatar svg {
    width: 20px;
    height: 20px;
  }

  .rs-ai-body {
    flex: 1;
    min-width: 0;
  }

  .rs-ai-sender {
    font-size: 13px;
    font-weight: 700;
    margin-bottom: 8px;
    color: var(--rs-ink, #1c1b19);
  }

  .rs-ai-card {
    background: var(--rs-white, #ffffff);
    border: 1px solid var(--rs-stone-border, #e5e1d8);
    border-radius: 12px;
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  /* LangGraph Trace Accordion */
  .rs-trace-box {
    background: var(--rs-ivory-soft, #fbf8f3);
    border: 1px solid var(--rs-stone-border, #e5e1d8);
    border-radius: 8px;
    overflow: hidden;
  }

  .rs-trace-header {
    width: 100%;
    background: transparent;
    border: none;
    padding: 10px 14px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    cursor: pointer;
    color: var(--rs-ink, #1c1b19);
    font-size: 12.5px;
    font-weight: 600;
  }

  .rs-trace-title {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .rs-trace-tag {
    font-size: 10.5px;
    font-weight: 500;
    color: var(--rs-stone-text, #6e6a61);
    background: var(--rs-stone-pill, #efece6);
    padding: 1px 6px;
    border-radius: 4px;
  }

  .rs-trace-list {
    list-style: none;
    margin: 0;
    padding: 10px 14px 12px;
    display: flex;
    flex-direction: column;
    gap: 6px;
    border-top: 1px solid var(--rs-stone-border, #e5e1d8);
  }

  .rs-trace-item {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    font-size: 12.5px;
    color: var(--rs-stone-text, #6e6a61);
  }

  .rs-check-olive {
    color: var(--rs-olive, #6b7b54);
    font-weight: 700;
  }

  /* Analysis Prose & Rendered Markdown */
  .rs-analysis-prose {
    font-size: 14px;
    line-height: 1.55;
    color: var(--rs-ink, #1c1b19);
    white-space: normal;
  }

  .rs-analysis-prose h1,
  .rs-analysis-prose h2,
  .rs-analysis-prose h3 {
    font-family: var(--rs-font-serif, "Newsreader", Georgia, serif);
    color: var(--rs-ink, #1c1b19);
    margin: 14px 0 6px;
    line-height: 1.25;
  }

  .rs-analysis-prose h2 {
    font-size: 18px;
    border-bottom: 1px solid var(--rs-stone-border, #e5e1d8);
    padding-bottom: 3px;
  }

  .rs-analysis-prose h3 {
    font-size: 15.5px;
  }

  .rs-analysis-prose h1:first-child,
  .rs-analysis-prose h2:first-child,
  .rs-analysis-prose h3:first-child {
    margin-top: 0;
  }

  .rs-analysis-prose p {
    margin: 0 0 6px;
  }

  .rs-analysis-prose p:last-child,
  .rs-analysis-prose ul:last-child,
  .rs-analysis-prose ol:last-child {
    margin-bottom: 0;
  }

  .rs-analysis-prose ul,
  .rs-analysis-prose ol {
    margin: 4px 0 8px;
    padding-left: 20px;
  }

  .rs-analysis-prose li {
    margin-bottom: 3px;
  }

  .rs-analysis-prose li > p {
    margin: 0;
  }

  .rs-analysis-prose strong {
    font-weight: 600;
    color: var(--rs-ink, #1c1b19);
  }

  .rs-analysis-prose code {
    font-family: "JetBrains Mono", ui-monospace, SFMono-Regular, monospace;
    font-size: 12.5px;
    background: var(--rs-orange-soft, #f9ebe4);
    color: var(--rs-orange, #c85a32);
    padding: 1px 5px;
    border-radius: 4px;
  }

  .rs-analysis-prose pre {
    background: var(--rs-ivory, #faf7f2);
    border: 1px solid var(--rs-stone-border, #e5e1d8);
    border-radius: 8px;
    padding: 10px 12px;
    overflow-x: auto;
    margin: 8px 0 10px;
  }

  .rs-analysis-prose pre code {
    background: transparent;
    color: var(--rs-ink, #1c1b19);
    padding: 0;
    font-size: 12px;
  }

  /* Citations & Inline Code Cards */
  .rs-citations-block {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .rs-citations-label {
    font-size: 12px;
    font-weight: 600;
    color: var(--rs-stone-text, #6e6a61);
  }

  .rs-citation-pills {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .rs-citation-pill {
    background: var(--rs-orange-soft, #f9ebe4);
    color: var(--rs-orange, #c85a32);
    font-family: "JetBrains Mono", ui-monospace, SFMono-Regular, monospace;
    font-size: 11.5px;
    padding: 2px 8px;
    border-radius: 5px;
    border: 1px solid #efd5c9;
  }

  .rs-code-card {
    background: var(--rs-ivory, #faf7f2);
    border: 1px solid var(--rs-stone-border, #e5e1d8);
    border-radius: 8px;
    overflow: hidden;
  }

  .rs-code-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 8px 12px;
    border-bottom: 1px solid var(--rs-stone-border, #e5e1d8);
    background: #fdfbf7;
  }

  .rs-code-title {
    font-size: 12px;
    font-weight: 600;
    color: var(--rs-ink, #1c1b19);
    font-family: "JetBrains Mono", ui-monospace, SFMono-Regular, monospace;
  }

  .rs-code-btn {
    background: var(--rs-white, #ffffff);
    border: 1px solid var(--rs-stone-border, #e5e1d8);
    border-radius: 5px;
    font-size: 11.5px;
    color: var(--rs-ink, #1c1b19);
    padding: 3px 9px;
    cursor: pointer;
  }

  .rs-code-btn:hover {
    background: var(--rs-stone-pill, #efece6);
  }

  .rs-code-pre {
    margin: 0;
    padding: 12px;
    font-family: "JetBrains Mono", ui-monospace, SFMono-Regular, monospace;
    font-size: 12px;
    line-height: 1.55;
    overflow-x: auto;
    color: var(--rs-ink, #1c1b19);
  }

  /* Verification Strip */
  .rs-verification-strip {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    background: var(--rs-olive-soft, #e8ece2);
    color: var(--rs-olive-dark, #4a5638);
    padding: 9px 12px;
    border-radius: 7px;
    font-size: 12.5px;
    line-height: 1.4;
  }

  /* Action Buttons Row */
  .rs-action-row {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 12px;
  }

  .rs-btn-primary {
    background: var(--rs-orange, #c85a32);
    color: #ffffff;
    border: 1px solid var(--rs-orange, #c85a32);
    border-radius: 7px;
    padding: 7px 14px;
    font-size: 12.5px;
    font-weight: 500;
    cursor: pointer;
    transition: background 0.15s ease;
  }

  .rs-btn-primary:hover:not(:disabled) {
    background: var(--rs-orange-hover, #b14d29);
  }

  .rs-btn-primary:disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }

  .rs-btn-outline {
    background: var(--rs-white, #ffffff);
    color: var(--rs-ink, #1c1b19);
    border: 1px solid var(--rs-stone-border, #e5e1d8);
    border-radius: 7px;
    padding: 7px 14px;
    font-size: 12.5px;
    font-weight: 500;
    cursor: pointer;
  }

  .rs-btn-outline:hover:not(:disabled) {
    background: var(--rs-stone-pill, #efece6);
  }

  .rs-btn-outline:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }

  .rs-btn-danger-outline {
    background: var(--rs-white, #ffffff);
    color: var(--rs-orange, #c85a32);
    border: 1px solid #efd5c9;
    border-radius: 7px;
    padding: 7px 14px;
    font-size: 12.5px;
    font-weight: 500;
    cursor: pointer;
    transition: background 0.15s ease;
  }

  .rs-btn-danger-outline:hover:not(:disabled) {
    background: var(--rs-orange-soft, #f9ebe4);
  }

  .rs-btn-danger-outline:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }

  /* Bottom Sticky Prompt Bar */
  .rs-prompt-bar-wrap {
    max-width: 880px;
    width: 100%;
    margin: 0 auto;
    padding: 12px 32px 20px;
  }

  .rs-prompt-bar {
    display: flex;
    align-items: center;
    gap: 10px;
    background: var(--rs-white, #ffffff);
    border: 1px solid var(--rs-stone-border, #e5e1d8);
    border-radius: 12px;
    padding: 6px 8px 6px 12px;
    box-shadow: 0 2px 6px rgba(28, 27, 25, 0.04);
  }

  .rs-prompt-repo-select {
    background: var(--rs-stone-pill, #efece6);
    border: none;
    border-radius: 7px;
    padding: 6px 8px;
    font-size: 12px;
    color: var(--rs-ink, #1c1b19);
    cursor: pointer;
    max-width: 150px;
  }

  .rs-prompt-input {
    flex: 1;
    border: none;
    outline: none;
    background: transparent;
    font-size: 14px;
    color: var(--rs-ink, #1c1b19);
    font-family: var(--rs-font-sans, "Inter", system-ui, sans-serif);
    padding: 6px 4px;
  }

  .rs-prompt-input::placeholder {
    color: var(--rs-stone-text, #6e6a61);
  }

  .rs-send-btn {
    background: var(--rs-orange, #c85a32);
    color: #ffffff;
    border: none;
    border-radius: 8px;
    padding: 7px 16px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
  }

  .rs-send-btn:hover:not(:disabled) {
    background: var(--rs-orange-hover, #b14d29);
  }

  .rs-send-btn:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }

  .rs-prompt-hint {
    font-size: 12px;
    color: var(--rs-stone-text, #6e6a61);
    margin: 8px 4px 0;
  }

  .rs-link-btn {
    background: none;
    border: none;
    color: var(--rs-orange, #c85a32);
    text-decoration: underline;
    cursor: pointer;
    padding: 0;
    font-size: inherit;
  }

  /* Ingestion & Security Pages */
  .rs-page-container {
    max-width: 960px;
    width: 100%;
    margin: 0 auto;
    padding: 28px 32px 48px;
  }

  .rs-page-header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 16px;
    margin-bottom: 22px;
  }

  .rs-card {
    background: var(--rs-white, #ffffff);
    border: 1px solid var(--rs-stone-border, #e5e1d8);
    border-radius: 10px;
    padding: 16px 18px;
  }

  .rs-form-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
    margin-bottom: 18px;
  }

  .rs-span-2 {
    grid-column: span 2;
  }

  .rs-input {
    width: 100%;
    padding: 9px 12px;
    background: var(--rs-ivory, #faf7f2);
    border: 1px solid var(--rs-stone-border, #e5e1d8);
    border-radius: 7px;
    font-size: 13.5px;
    color: var(--rs-ink, #1c1b19);
    font-family: var(--rs-font-sans, "Inter", system-ui, sans-serif);
  }

  .rs-input:focus {
    outline: none;
    border-color: var(--rs-orange, #c85a32);
    background: var(--rs-white, #ffffff);
  }

  .rs-list-stack {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .rs-repo-card,
  .rs-finding-card {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    flex-wrap: wrap;
  }

  .rs-repo-card-title {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 4px;
  }

  /* Stats Strip */
  .rs-stats-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 12px;
    margin-bottom: 24px;
  }

  .rs-stat-card {
    background: var(--rs-white, #ffffff);
    border: 1px solid var(--rs-stone-border, #e5e1d8);
    border-radius: 10px;
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .rs-stat-label {
    font-size: 12px;
    color: var(--rs-stone-text, #6e6a61);
    font-weight: 500;
  }

  .rs-stat-value {
    font-family: var(--rs-font-serif, "Newsreader", Georgia, serif);
    font-size: 28px;
    font-weight: 600;
    color: var(--rs-ink, #1c1b19);
  }

  .rs-text-orange {
    color: var(--rs-orange, #c85a32);
  }

  .rs-section-heading {
    font-family: var(--rs-font-serif, "Newsreader", Georgia, serif);
    font-size: 19px;
    font-weight: 600;
    margin: 0 0 12px;
  }

  .rs-finding-title {
    display: block;
    margin-bottom: 4px;
    font-size: 14px;
  }

  /* Status Pills */
  .rs-pill-olive,
  .rs-pill-orange,
  .rs-pill-stone {
    padding: 3px 10px;
    border-radius: 999px;
    font-size: 11.5px;
    font-weight: 600;
    text-transform: capitalize;
    white-space: nowrap;
  }

  .rs-pill-olive {
    background: var(--rs-olive-soft, #e8ece2);
    color: var(--rs-olive-dark, #4a5638);
  }

  .rs-pill-orange {
    background: var(--rs-orange-soft, #f9ebe4);
    color: var(--rs-orange, #c85a32);
  }

  .rs-pill-stone {
    background: var(--rs-stone-pill, #efece6);
    color: var(--rs-stone-text, #6e6a61);
  }

  /* Banners */
  .rs-banner {
    padding: 10px 14px;
    border-radius: 8px;
    font-size: 13px;
    margin-bottom: 14px;
  }

  .rs-banner-info {
    background: var(--rs-olive-soft, #e8ece2);
    color: var(--rs-olive-dark, #4a5638);
    border: 1px solid #d2dac8;
  }

  .rs-banner-error {
    background: var(--rs-orange-soft, #f9ebe4);
    color: var(--rs-orange, #c85a32);
    border: 1px solid #efd5c9;
  }

  .rs-empty-hint {
    color: var(--rs-stone-text, #6e6a61);
    font-size: 13px;
    margin: 0;
  }

  @media (max-width: 768px) {
    .rs-stats-grid {
      grid-template-columns: repeat(2, 1fr);
    }
    .rs-form-grid {
      grid-template-columns: 1fr;
    }
    .rs-span-2 {
      grid-column: span 1;
    }
    .rs-repo-context {
      display: none;
    }
  }
`;

function Dashboard({ user, onLogout, isDemo = false, demoData = null }) {
  const [activeTab, setActiveTab] = useState("chat");
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [traceExpanded, setTraceExpanded] = useState(false);
  const [copiedId, setCopiedId] = useState(null);

  const [repositories, setRepositories] = useState([]);
  const [showRepoForm, setShowRepoForm] = useState(false);
  const [repoForm, setRepoForm] = useState({
    name: "",
    provider: "github",
    remote_url: "",
    default_branch: "main",
    description: "",
  });
  const [repoMessage, setRepoMessage] = useState("");
  const [repoSubmitting, setRepoSubmitting] = useState(false);

  const [investigations, setInvestigations] = useState([]);
  const [selectedRepository, setSelectedRepository] = useState("");
  const [investigationQuestion, setInvestigationQuestion] = useState("");
  const [investigationSubmitting, setInvestigationSubmitting] = useState(false);
  const [investigationMessage, setInvestigationMessage] = useState("");
  const [selectedInvestigation, setSelectedInvestigation] = useState(null);

  const [findings, setFindings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [openMenuId, setOpenMenuId] = useState(null);

  useEffect(() => {
    async function loadDashboard() {
      if (isDemo && demoData) {
     setRepositories(demoData.repositories);
     setInvestigations(demoData.investigations);
     setFindings(demoData.findings);
     setSelectedRepository(String(demoData.repositories[0]?.id || ""));
     setSelectedInvestigation(demoData.investigations[0] || null);
     setLoading(false);
     return;
   }
      try {
        const [repos, investigationsData, findingsData] = await Promise.all([
          apiRequest("/repositories"),
          apiRequest("/investigations"),
          apiRequest("/findings"),
        ]);

        setRepositories(repos);
        setInvestigations(investigationsData);
        setFindings(findingsData);

        const readyRepo = repos.find((r) => r.status === "ready");
        const initialRepoId = readyRepo
          ? String(readyRepo.id)
          : repos.length > 0
            ? String(repos[0].id)
            : "";

        setSelectedRepository("");
        setSelectedInvestigation(null);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    }

    loadDashboard();
  }, []);

  useEffect(() => {
    function handleClickOutside() {
      setOpenMenuId(null);
    }
    if (openMenuId !== null) {
      document.addEventListener("click", handleClickOutside);
    }
    return () => document.removeEventListener("click", handleClickOutside);
  }, [openMenuId]);

  async function handleDeleteInvestigation(item, event) {
    event.stopPropagation();
    setOpenMenuId(null);

    setInvestigations((prev) => prev.filter((inv) => inv.id !== item.id));
    if (selectedInvestigation?.id === item.id) {
      setSelectedInvestigation(null);
    }

    try {
      await apiRequest(`/investigations/${item.id}`, {
        method: "DELETE",
      });
    } catch (err) {
      console.warn("Delete not persisted on backend:", err.message);
    }
  }
  async function handleDeleteRepository(repo) {
    if (isDemo) {
      setRepoMessage("Demo mode is read-only. Sign in to delete repositories.");
      return;
    }

    const confirmed = window.confirm(
      `Delete "${repo.name}" and all of its investigations? This cannot be undone.`
    );
    if (!confirmed) return;

    setRepoMessage(`Deleting ${repo.name}...`);

    try {
      await apiRequest(`/repositories/${repo.id}`, {
        method: "DELETE",
      });

      setRepositories((prev) => prev.filter((item) => item.id !== repo.id));
      setInvestigations((prev) =>
        prev.filter((inv) => Number(inv.repository_id) !== Number(repo.id))
      );
      setFindings((prev) =>
        prev.filter((f) => Number(f.repository_id) !== Number(repo.id))
      );

      if (String(selectedRepository) === String(repo.id)) {
        setSelectedRepository("");
        setSelectedInvestigation(null);
      }

      setRepoMessage(`Deleted "${repo.name}" and its investigations.`);
    } catch (err) {
      setRepoMessage(`Delete failed: ${err.message}`);
    }
  }

  async function handleAddRepository(event) {
    event.preventDefault();
    setRepoSubmitting(true);
    setRepoMessage("");

    try {
      const repository = await apiRequest("/repositories", {
        method: "POST",
        body: JSON.stringify(repoForm),
      });

      setRepositories((previous) => [repository, ...previous]);
      if (!selectedRepository) {
        setSelectedRepository(String(repository.id));
      }

      setRepoForm({
        name: "",
        provider: "github",
        remote_url: "",
        default_branch: "main",
        description: "",
      });

      setShowRepoForm(false);
      setRepoMessage("Repository registered successfully!");
    } catch (err) {
      setRepoMessage(err.message);
    } finally {
      setRepoSubmitting(false);
    }
  }

  async function handleRepositoryAction(repo) {
    const isInitialIngestion = repo.status === "pending";
    const action = isInitialIngestion ? "ingest" : "sync";

    setRepoMessage(
      isInitialIngestion
        ? `Ingesting ${repo.name}...`
        : `Synchronizing ${repo.name}...`
    );

    try {
      const result = await apiRequest(`/repositories/${repo.id}/${action}`, {
        method: "POST",
      });

      setRepositories((previous) =>
        previous.map((item) =>
          item.id === repo.id ? { ...item, status: result.status } : item
        )
      );

      setRepoMessage(
        `${result.message} ${result.commits_processed ?? 0} most recent commits processed (${result.commits_inserted ?? 0} new, ${result.commits_updated ?? 0} updated).`
      );
    } catch (err) {
      setRepoMessage(
        `${isInitialIngestion ? "Ingestion" : "Synchronization"} failed: ${err.message}`
      );

      setRepositories((previous) =>
        previous.map((item) =>
          item.id === repo.id ? { ...item, status: "failed" } : item
        )
      );
    }
  }

  async function handleDependencyIngestion(repositoryId) {
    setRepoMessage("Ingesting repository dependencies...");

    try {
      const result = await apiRequest(
        `/repositories/${repositoryId}/dependencies/ingest`,
        { method: "POST" }
      );

      setRepoMessage(
        `Dependencies ingested! ${result.dependencies_found ?? 0} found, ${result.dependencies_inserted ?? 0} new, ${result.dependencies_updated ?? 0} updated.`
      );
    } catch (err) {
      setRepoMessage(`Dependency ingestion failed: ${err.message}`);
    }
  }

  async function handleSecurityScan(repositoryId) {
    setRepoMessage("Scanning dependencies for vulnerabilities...");

    try {
      const result = await apiRequest(
        `/repositories/${repositoryId}/dependencies/scan`,
        { method: "POST" }
      );

      setRepoMessage(
        `Security scan completed! ${result.dependencies_scanned ?? 0} dependencies scanned, ${result.findings_created ?? 0} findings created, ${result.findings_updated ?? 0} updated.`
      );

      const updatedFindings = await apiRequest("/findings");
      setFindings(updatedFindings);
    } catch (err) {
      setRepoMessage(`Security scan failed: ${err.message}`);
    }
  }

  async function handleCreateInvestigation(event) {
    event.preventDefault();

    if (!selectedRepository || !investigationQuestion.trim()) {
      setInvestigationMessage("Select a repository and enter a question.");
      return;
    }

    setInvestigationSubmitting(true);
    setInvestigationMessage("Running AI investigation...");

    try {
      const result = await apiRequest("/investigations", {
        method: "POST",
        body: JSON.stringify({
          repository_id: Number(selectedRepository),
          question: investigationQuestion.trim(),
        }),
      });

      setInvestigations((previous) => [
        result,
        ...previous.filter((item) => item.id !== result.id),
      ]);

      setSelectedInvestigation(result);
      setInvestigationQuestion("");
      setActiveTab("chat");
      setTraceExpanded(false);

      setInvestigationMessage(
        `Investigation completed! ${result.evidence_count ?? 0} evidence items retrieved.`
      );
    } catch (err) {
      setInvestigationMessage(`Investigation failed: ${err.message}`);
    } finally {
      setInvestigationSubmitting(false);
    }
  }
  const TRACE_LABELS = {
  planning_agent: "Query planning",
  code_retrieval_agent: "Code retrieval",
  git_history_agent: "Git history retrieval",
  dependency_security_agent: "Dependency & security lookup",
  combine_evidence: "Evidence synthesis",
  verification_agent: "Evidence verification",
  report_generation_agent: "Report generation",
  claim_verification_agent: "Claim verification",
};

  function handleCopyText(text, id) {
    if (!text) return;
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 1800);
  }

  function handleExportReport(inv) {
    if (!inv) return;
    const report = [
      `# Investigation #${inv.id}`,
      `**Question:** ${inv.question}`,
      `**Status:** ${inv.status}`,
      `**Evidence Count:** ${inv.evidence_count ?? 0}`,
      "",
      "## AI Analysis",
      inv.answer || "No report generated.",
      "",
      "## Citations",
      ...(inv.citations || []).map(
        (c, i) =>
          `- **${c.citation_id || `Evidence ${i + 1}`}** (${c.evidence_type}): ${c.file_path || c.package || c.commit_message || "Reference"}${c.start_line != null ? `:${c.start_line}-${c.end_line}` : ""}`
      ),
      "",
      "## Verification Result",
      "```json",
      JSON.stringify(inv.verification_result || {}, null, 2),
      "```",
    ].join("\n");

    const blob = new Blob([report], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `reposentry-investigation-${inv.id}.md`;
    a.click();
    URL.revokeObjectURL(url);
  }

  const activeRepoObj = repositories.find(
    (r) => String(r.id) === String(selectedRepository)
  );
  const readyRepositories = repositories.filter((r) => r.status === "ready");
  const filteredInvestigations = selectedRepository
    ? investigations.filter(
        (inv) => String(inv.repository_id) === String(selectedRepository)
      )
    : investigations;

  // Map raw DB id -> 1-based number within the current repo (oldest = #1, newest = #N)
  // Map raw DB id -> 1-based number within the current repo (oldest = #1, newest = #N)
  const repoInvestigationNumber = {};
  [...filteredInvestigations]
    .sort((a, b) => Number(a.id) - Number(b.id))
    .forEach((inv, idx) => {
      repoInvestigationNumber[inv.id] = idx + 1;
    });

  // Scope security findings to the selected repository (or all if none selected)
  const filteredFindings = selectedRepository
    ? findings.filter(
        (f) => String(f.repository_id) === String(selectedRepository)
      )
    : findings;

  const criticalCount = filteredFindings.filter(
    (f) => f.severity?.toLowerCase() === "critical"
  ).length;
  const highCount = filteredFindings.filter(
    (f) => f.severity?.toLowerCase() === "high"
  ).length;

  const userInitial = user?.full_name
    ? user.full_name.charAt(0).toUpperCase()
    : "D";

  if (loading) {
    return (
      <>
        <style>{DASHBOARD_STYLES}</style>
        <div className="rs-loading-screen">
          <p>Loading reposentry workspace...</p>
        </div>
      </>
    );
  }

  return (
    <>
      <style>{DASHBOARD_STYLES}</style>
      <div className="rs-app">
        <header className="rs-topbar">
          <div className="rs-topbar-left">
            <button
              className="rs-icon-btn"
              onClick={() => setSidebarOpen(!sidebarOpen)}
              title="Toggle history sidebar"
              type="button"
            >
              {sidebarOpen ? "«" : "»"}
            </button>

            <div className="rs-brand">
              <svg
                className="rs-brand-shield"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.9"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
                <path d="M9 12l2 2 4-4" />
              </svg>
              <span className="rs-brand-name">RepoSentry AI</span>
            </div>

            <span className="rs-divider" />

            <div className="rs-repo-context">
              <span className="rs-repo-slug">
                {activeRepoObj ? activeRepoObj.name : "no repo selected"}
              </span>
              <span className="rs-dot-sep">·</span>
              <span className="rs-branch-pill">
                {activeRepoObj?.default_branch || "main"}
              </span>
            </div>
          </div>

          <nav className="rs-nav-tabs">
            <button
              type="button"
              className={`rs-nav-tab ${activeTab === "chat" ? "active" : ""}`}
              onClick={() => setActiveTab("chat")}
            >
              Chat
            </button>
            <button
              type="button"
              className={`rs-nav-tab ${activeTab === "ingestion" ? "active" : ""}`}
              onClick={() => setActiveTab("ingestion")}
            >
              Ingestion &amp; Scope
            </button>
            <button
              type="button"
              className={`rs-nav-tab ${activeTab === "security" ? "active" : ""}`}
              onClick={() => setActiveTab("security")}
            >
              Security &amp; Metrics
            </button>
          </nav>

          <div className="rs-topbar-right">
            <button
              type="button"
              className="rs-text-btn"
              onClick={() => setActiveTab("security")}
            >
              Findings ({filteredFindings.length})
            </button>
            {user && !isDemo && (
              <button
                type="button"
                className="rs-text-btn"
                onClick={onLogout}
                title="Sign out"
              >
                Sign out
              </button>
            )}
            <div className="rs-avatar-sm" title={user?.full_name || "Developer"}>
              {userInitial}
            </div>
          </div>
        </header>

        <div className="rs-workspace">
          {sidebarOpen && (
            <aside className="rs-sidebar">
              <div className="rs-sidebar-header">
                <span>History</span>
                <button
                  type="button"
                  className="rs-icon-btn"
                  onClick={() => setSidebarOpen(false)}
                  title="Collapse sidebar"
                >
                  «
                </button>
              </div>

              <button
                type="button"
                className="rs-new-inv-btn"
                onClick={() => {
                  setSelectedInvestigation(null);
                  setInvestigationMessage("");
                  setActiveTab("chat");
                }}
              >
                + New Investigation
              </button>

              <div className="rs-history-section">
                <div className="rs-history-label">Recent Investigations</div>
                {filteredInvestigations.length === 0 ? (
                  <p className="rs-empty-hint">
                    No investigations for this repository yet.
                  </p>
                ) : (
                  <ul className="rs-history-list">
                    {filteredInvestigations.map((item) => {
                      const isActive = selectedInvestigation?.id === item.id;
                      const isMenuOpen = openMenuId === item.id;

                      return (
                        <li key={item.id} className="rs-history-row">
                          <div
                            className={`rs-history-item-wrap ${isActive && activeTab === "chat" ? "active" : ""}`}
                            onClick={() => {
                              setSelectedInvestigation(item);
                              setActiveTab("chat");
                            }}
                          >
                            <span className="rs-history-text" title={item.question}>
                              {item.question}
                            </span>

                            <button
                              type="button"
                              className="rs-dots-btn"
                              title="More options"
                              onClick={(e) => {
                                e.stopPropagation();
                                setOpenMenuId(isMenuOpen ? null : item.id);
                              }}
                            >
                              ⋮
                            </button>
                          </div>

                          {isMenuOpen && (
                            <div
                              className="rs-history-menu"
                              onClick={(e) => e.stopPropagation()}
                            >
                              <button
                                type="button"
                                className="rs-history-menu-item danger"
                                onClick={(e) => handleDeleteInvestigation(item, e)}
                              >
                                Delete
                              </button>
                            </div>
                          )}
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>

              <div className="rs-sidebar-footer">
                <span className="rs-status-dot" />
                <span>All systems operational</span>
              </div>
            </aside>
          )}

          <main className="rs-main">
            {error && <div className="rs-banner rs-banner-error">{error}</div>}

            {activeTab === "chat" && (
              <div className="rs-chat-container">
                <div className="rs-chat-scroll">
                  <div className="rs-chat-inner">
                    {selectedInvestigation ? (
                      <>
                        <div className="rs-inv-header">
                          <div>
                            <h1 className="rs-inv-title">
                              Investigation #
                              {repoInvestigationNumber[selectedInvestigation.id] ??
                                selectedInvestigation.id}
                              :{" "}
                              {selectedInvestigation.question.length > 68
                                ? selectedInvestigation.question.slice(0, 68) + "…"
                                : selectedInvestigation.question}
                            </h1>
                            <p className="rs-inv-subtitle">
                              {activeRepoObj?.name || "Repository"} · LangGraph
                              Agent workflow ·{" "}
                              {selectedInvestigation.evidence_count ?? 0} evidence
                              items retrieved
                            </p>
                          </div>
                          <span className="rs-pill-olive">
                            {selectedInvestigation.status || "Verified Resolution"}
                          </span>
                        </div>

                        <div className="rs-msg-row">
                          <div className="rs-avatar-dev">Dev</div>
                          <div className="rs-user-bubble">
                            {selectedInvestigation.question}
                          </div>
                        </div>

                        <div className="rs-msg-row">
                          <div className="rs-ai-avatar">
                            <svg
                              viewBox="0 0 24 24"
                              fill="none"
                              stroke="currentColor"
                              strokeWidth="1.9"
                              strokeLinecap="round"
                              strokeLinejoin="round"
                            >
                              <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
                            </svg>
                          </div>

                          <div className="rs-ai-body">
                            <div className="rs-ai-sender">RepoSentry AI</div>

                            <div className="rs-ai-card">
                              {selectedInvestigation.execution_trace?.length > 0 && (
                                <div className="rs-trace-box">
                                  <button
                                    type="button"
                                    className="rs-trace-header"
                                    onClick={() =>
                                      setTraceExpanded(!traceExpanded)
                                    }
                                  >
                                    <span className="rs-trace-title">
                                      &lt;&gt; LangGraph Agent Analysis —{" "}
                                      {selectedInvestigation.execution_trace.length}{" "}
                                      steps
                                      <span className="rs-trace-tag">
                                        LangGraph
                                      </span>
                                    </span>
                                    <span>{traceExpanded ? "⌃" : "⌄"}</span>
                                  </button>

                                  {traceExpanded && (
                                    <ul className="rs-trace-list">
                                      {selectedInvestigation.execution_trace.map(
                                        (step, idx) => (
                                          <li key={idx} className="rs-trace-item">
                                            <span className="rs-check-olive">✓</span>
                                            <span>{TRACE_LABELS[step] || step.replace(/_/g, " ")}</span>
                                          </li>
                                        )
                                      )}
                                    </ul>
                                  )}
                                </div>
                              )}

                              <div className="rs-analysis-prose">
                                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                                  {selectedInvestigation.answer || "No report generated."}
                                </ReactMarkdown>
                              </div>

                              {selectedInvestigation.citations?.length > 0 && (
                                <div className="rs-citations-block">
                                  <div className="rs-citations-label">
                                    Evidence Citations (
                                    {selectedInvestigation.citations.length})
                                  </div>
                                  <div className="rs-citation-pills">
                                    {selectedInvestigation.citations.map(
                                      (citation, index) => (
                                        <span
                                          key={citation.citation_id || index}
                                          className="rs-citation-pill"
                                          title={citation.excerpt || ""}
                                        >
                                          {citation.file_path ||
                                            citation.package ||
                                            citation.citation_id ||
                                            `Evidence ${index + 1}`}
                                          {citation.start_line != null
                                            ? `:${citation.start_line}-${citation.end_line}`
                                            : ""}
                                        </span>
                                      )
                                    )}
                                  </div>

                                  {selectedInvestigation.citations.map(
                                    (citation, index) =>
                                      citation.excerpt ? (
                                        <div
                                          key={`excerpt-${citation.citation_id || index}`}
                                          className="rs-code-card"
                                        >
                                          <div className="rs-code-header">
                                            <span className="rs-code-title">
                                              {citation.citation_id ||
                                                `Evidence ${index + 1}`}{" "}
                                              —{" "}
                                              {citation.file_path ||
                                                citation.package ||
                                                citation.evidence_type}
                                              {citation.start_line != null &&
                                                ` (Lines ${citation.start_line}–${citation.end_line})`}
                                            </span>
                                            <button
                                              type="button"
                                              className="rs-code-btn"
                                              onClick={() =>
                                                handleCopyText(
                                                  citation.excerpt,
                                                  `cit-${index}`
                                                )
                                              }
                                            >
                                              {copiedId === `cit-${index}`
                                                ? "Copied"
                                                : "Copy"}
                                            </button>
                                          </div>
                                          <pre className="rs-code-pre">
                                            {citation.excerpt}
                                          </pre>
                                        </div>
                                      ) : null
                                  )}
                                </div>
                              )}

                              {selectedInvestigation.verification_result && (
                                <div className="rs-verification-strip">
                                  <span className="rs-check-olive">✓</span>
                                  <span>
                                    <strong>Verification:</strong>{" "}
                                    {typeof selectedInvestigation.verification_result ===
                                    "object"
                                      ? JSON.stringify(
                                          selectedInvestigation.verification_result
                                        )
                                      : String(
                                          selectedInvestigation.verification_result
                                        )}
                                  </span>
                                </div>
                              )}
                            </div>

                            <div className="rs-action-row">
                              <button
                                type="button"
                                className="rs-btn-primary"
                                onClick={() =>
                                  handleExportReport(selectedInvestigation)
                                }
                              >
                                Export cited report
                              </button>
                              <button
                                type="button"
                                className="rs-btn-outline"
                                onClick={() => setActiveTab("security")}
                              >
                                View security findings ({findings.length})
                              </button>
                              <button
                                type="button"
                                className="rs-btn-outline"
                                onClick={() => setActiveTab("ingestion")}
                              >
                                Manage repository scope
                              </button>
                            </div>
                          </div>
                        </div>
                      </>
                    ) : (
                      <div className="rs-empty-chat">
                        <h1 className="rs-inv-title">
                          Start a new code investigation
                        </h1>
                        <p className="rs-inv-subtitle">
                          Ask reposentry to trace vulnerabilities, analyze commits,
                          or audit dependencies with grounded line-level citations.
                        </p>
                      </div>
                    )}

                    {investigationMessage && (
                      <div className="rs-banner rs-banner-info">
                        {investigationMessage}
                      </div>
                    )}
                  </div>
                </div>

                <form
                  className="rs-prompt-bar-wrap"
                  onSubmit={handleCreateInvestigation}
                >
                  <div className="rs-prompt-bar">
                    <select
                      className="rs-prompt-repo-select"
                      value={selectedRepository}
                      onChange={(e) => {
                        const nextRepoId = e.target.value;
                        setSelectedRepository(nextRepoId);
                        const matchingInv = investigations.find(
                          (inv) => String(inv.repository_id) === String(nextRepoId)
                        );
                        setSelectedInvestigation(matchingInv || null);
                      }}
                      required
                      title="Select target repository"
                    >
                      <option value="">Select repo…</option>
                      {readyRepositories.map((repo) => (
                        <option key={repo.id} value={repo.id}>
                          {repo.name}
                        </option>
                      ))}
                    </select>

                    <input
                      type="text"
                      className="rs-prompt-input"
                      placeholder="Ask reposentry to investigate, refactor, or test..."
                      value={investigationQuestion}
                      onChange={(e) => setInvestigationQuestion(e.target.value)}
                      required
                    />

                    <button
                      type="submit"
                      className="rs-send-btn"
                      disabled={
                        investigationSubmitting ||
                        readyRepositories.length === 0
                      }
                    >
                      {investigationSubmitting ? "Running…" : "Send"}
                    </button>
                  </div>
                  {readyRepositories.length === 0 && (
                    <p className="rs-prompt-hint">
                      Ingest a repository in{" "}
                      <button
                        type="button"
                        className="rs-link-btn"
                        onClick={() => setActiveTab("ingestion")}
                      >
                        Ingestion &amp; Scope
                      </button>{" "}
                      before running an investigation.
                    </p>
                  )}
                </form>
              </div>
            )}

            {activeTab === "ingestion" && (
              <div className="rs-page-container">
                <div className="rs-page-header">
                  <div>
                    <h1 className="rs-inv-title">Ingestion &amp; Scope</h1>
                    <p className="rs-inv-subtitle">
                      Register repositories, sync commit history, parse
                      dependency manifests, and trigger vulnerability scans.
                    </p>
                  </div>
                  <button
                    type="button"
                    className="rs-btn-primary"
                    onClick={() => setShowRepoForm(!showRepoForm)}
                  >
                    {showRepoForm ? "Cancel" : "+ Add Repository"}
                  </button>
                </div>

                {showRepoForm && (
                  <form
                    className="rs-card rs-form-grid"
                    onSubmit={handleAddRepository}
                  >
                    <input
                      className="rs-input"
                      placeholder="Repository name"
                      value={repoForm.name}
                      onChange={(e) =>
                        setRepoForm({ ...repoForm, name: e.target.value })
                      }
                      required
                    />
                    <select
                      className="rs-input"
                      value={repoForm.provider}
                      onChange={(e) =>
                        setRepoForm({ ...repoForm, provider: e.target.value })
                      }
                    >
                      <option value="github">GitHub</option>
                      <option value="gitlab">GitLab</option>
                    </select>
                    <input
                      className="rs-input rs-span-2"
                      type="url"
                      placeholder="Repository URL (https://...)"
                      value={repoForm.remote_url}
                      onChange={(e) =>
                        setRepoForm({ ...repoForm, remote_url: e.target.value })
                      }
                      required
                    />
                    <input
                      className="rs-input"
                      placeholder="Default branch"
                      value={repoForm.default_branch}
                      onChange={(e) =>
                        setRepoForm({
                          ...repoForm,
                          default_branch: e.target.value,
                        })
                      }
                      required
                    />
                    <textarea
                      className="rs-input rs-span-2"
                      placeholder="Description (optional)"
                      rows={2}
                      value={repoForm.description}
                      onChange={(e) =>
                        setRepoForm({
                          ...repoForm,
                          description: e.target.value,
                        })
                      }
                    />
                    <div>
                      <button
                        type="submit"
                        className="rs-btn-primary"
                        disabled={repoSubmitting}
                      >
                        {repoSubmitting
                          ? "Registering..."
                          : "Register Repository"}
                      </button>
                    </div>
                  </form>
                )}

                {repoMessage && (
                  <div className="rs-banner rs-banner-info">{repoMessage}</div>
                )}

                <div className="rs-list-stack">
                  {repositories.length === 0 ? (
                    <div className="rs-card">
                      <p className="rs-empty-hint">
                        No repositories registered yet.
                      </p>
                    </div>
                  ) : (
                    repositories.map((repo) => (
                      <article className="rs-card rs-repo-card" key={repo.id}>
                        <div>
                          <div className="rs-repo-card-title">
                            <strong>{repo.name}</strong>
                            <span
                              className={
                                repo.status === "ready"
                                  ? "rs-pill-olive"
                                  : repo.status === "failed"
                                    ? "rs-pill-orange"
                                    : "rs-pill-stone"
                              }
                            >
                              {repo.status}
                            </span>
                          </div>
                          <p className="rs-inv-subtitle">
                            {repo.remote_url || "Local repository"} · branch:{" "}
                            {repo.default_branch || "main"}
                          </p>
                        </div>

                        <div className="rs-action-row">
                          <button
                            type="button"
                            className="rs-btn-outline"
                            disabled={
                              repo.status === "ingesting" ||
                              repo.status === "syncing"
                            }
                            onClick={() => handleRepositoryAction(repo)}
                          >
                            {repo.status === "pending"
                              ? "Ingest"
                              : repo.status === "ingesting" ||
                                  repo.status === "syncing"
                                ? "Processing..."
                                : "Sync"}
                          </button>
                          <button
                            type="button"
                            className="rs-btn-outline"
                            disabled={repo.status !== "ready"}
                            onClick={() => handleDependencyIngestion(repo.id)}
                          >
                            Ingest Dependencies
                          </button>
                          <button
                            type="button"
                            className="rs-btn-primary"
                            disabled={repo.status !== "ready"}
                            onClick={() => handleSecurityScan(repo.id)}
                          >
                            Security Scan
                          </button>
                          <button
                            type="button"
                            className="rs-btn-danger-outline"
                            disabled={
                              repo.status === "ingesting" ||
                              repo.status === "syncing"
                            }
                            onClick={() => handleDeleteRepository(repo)}
                          >
                            Delete
                          </button>
                        </div>
                      </article>
                    ))
                  )}
                </div>
              </div>
            )}

            {activeTab === "security" && (
              <div className="rs-page-container">
                <div className="rs-page-header">
                  <div>
                    <h1 className="rs-inv-title">Security &amp; Metrics</h1>
                    <p className="rs-inv-subtitle">
                      {activeRepoObj
                        ? `Evidence-backed findings and metrics for ${activeRepoObj.name}.`
                        : "Evidence-backed findings, confidence scores, and workspace coverage overview."}
                    </p>
                  </div>
                </div>

                <div className="rs-stats-grid">
                  <div className="rs-stat-card">
                    <span className="rs-stat-label">
                      {activeRepoObj ? "Selected Repo" : "Repositories"}
                    </span>
                    <strong className="rs-stat-value">
                      {activeRepoObj ? 1 : repositories.length}
                    </strong>
                  </div>
                  <div className="rs-stat-card">
                    <span className="rs-stat-label">Investigations</span>
                    <strong className="rs-stat-value">
                      {filteredInvestigations.length}
                    </strong>
                  </div>
                  <div className="rs-stat-card">
                    <span className="rs-stat-label">Security Findings</span>
                    <strong className="rs-stat-value">
                      {filteredFindings.length}
                    </strong>
                  </div>
                  <div className="rs-stat-card">
                    <span className="rs-stat-label">Critical / High</span>
                    <strong className="rs-stat-value rs-text-orange">
                      {criticalCount + highCount}
                    </strong>
                  </div>
                </div>

                <h2 className="rs-section-heading">Security Findings</h2>
                <div className="rs-list-stack">
                  {filteredFindings.length === 0 ? (
                    <div className="rs-card">
                      <p className="rs-empty-hint">
                        No security findings for{" "}
                        {activeRepoObj ? activeRepoObj.name : "this workspace"}{" "}
                        yet. Run a Security Scan from Ingestion &amp; Scope.
                      </p>
                    </div>
                  ) : (
                    filteredFindings.map((finding) => {
                      const sev = finding.severity?.toLowerCase();
                      const pillClass =
                        sev === "critical" || sev === "high"
                          ? "rs-pill-orange"
                          : sev === "medium"
                            ? "rs-pill-stone"
                            : "rs-pill-olive";

                      return (
                        <article
                          className="rs-card rs-finding-card"
                          key={finding.id}
                        >
                          <div>
                            <strong className="rs-finding-title">
                              {finding.title}
                            </strong>
                            <p className="rs-inv-subtitle">
                              <code>{finding.file_path}</code> · Confidence:{" "}
                              {finding.confidence_score ?? "N/A"}
                              {finding.confidence_score != null ? "%" : ""}
                            </p>
                          </div>
                          <span className={pillClass}>{finding.severity}</span>
                        </article>
                      );
                    })
                  )}
                </div>
              </div>
            )}
          </main>
        </div>
      </div>
    </>
  );
}

export default Dashboard;
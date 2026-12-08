import { useEffect, useState } from "react";
import Sidebar from "../components/Sidebar";
import ChatWindow from "../components/ChatWindow";
import ChatInput from "../components/ChatInput";
import Documents from "./Documents";
import Monitoring from "./Monitoring";
import { createConversation, getConversation, queryConversation } from "../api/conversations";
import { getWorkspaces } from "../api/workspaces";

function titleFromQuestion(question) {
    const value = question.trim();
    return value.length > 40 ? `${value.slice(0, 40)}...` : value || "New Conversation";
}

function Chat({ user, onLogout }) {
    const [workspaces, setWorkspaces] = useState([]);
    const [workspaceId, setWorkspaceId] = useState(localStorage.getItem("researchrag_workspace") || "");
    const [conversationId, setConversationId] = useState(null);
    const [messages, setMessages] = useState([]);
    const [loading, setLoading] = useState(false);
    const [page, setPage] = useState("chat");
    const [workspaceLoading, setWorkspaceLoading] = useState(true);

    useEffect(() => {
        let mounted = true;
        getWorkspaces().then((items) => {
            if (!mounted) return;
            setWorkspaces(items);
            const saved = items.find((item) => item.id === workspaceId);
            const selected = saved?.id || items[0]?.id || "";
            setWorkspaceId(selected);
            if (selected) localStorage.setItem("researchrag_workspace", selected);
        }).catch((error) => console.error("Unable to load workspaces", error))
          .finally(() => mounted && setWorkspaceLoading(false));
        return () => { mounted = false; };
    }, []);

    function handleWorkspaceChange(id) {
        setWorkspaceId(id);
        localStorage.setItem("researchrag_workspace", id);
        setConversationId(null);
        setMessages([]);
        setPage("chat");
    }

    function handleWorkspaceListChange(items) {
        setWorkspaces(items);
        if (!items.some((item) => item.id === workspaceId)) {
            const next = items[0]?.id || "";
            setWorkspaceId(next);
            if (next) localStorage.setItem("researchrag_workspace", next);
        }
    }

    async function loadConversation(id) {
        if (!id) {
            setConversationId(null);
            setMessages([]);
            setPage("chat");
            return;
        }
        try {
            setLoading(true);
            const data = await getConversation(id, workspaceId);
            if (data.conversation?.workspace_id !== workspaceId) {
                throw new Error("This conversation belongs to another workspace.");
            }
            setConversationId(id);
            setMessages((data.messages || []).map((message) => ({
                id: message.id, role: message.role, content: message.content,
                citations: message.citations || [],
            })));
            setPage("chat");
        } catch (error) {
            console.error("Failed to load conversation", error);
            setMessages([{ id: `error-${Date.now()}`, role: "assistant",
                content: error.response?.data?.detail || error.message || "Failed to load conversation.",
                citations: [] }]);
        } finally {
            setLoading(false);
        }
    }

    function handleConversationCreated(item) {
        setConversationId(item.id);
        setMessages([]);
        setPage("chat");
    }

    async function handleSend(question) {
        if (loading || !workspaceId || !question.trim()) return;
        let activeId = conversationId;
        try {
            setLoading(true);
            if (!activeId) {
                const item = await createConversation(titleFromQuestion(question), workspaceId);
                activeId = item.id;
                setConversationId(activeId);
            }
            setMessages((items) => [...items, {
                id: `user-${Date.now()}`, role: "user", content: question.trim(), citations: [],
            }]);
            const result = await queryConversation(activeId, question.trim(), workspaceId);
            setMessages((items) => [...items, {
                id: result.messages?.assistant?.id || `assistant-${Date.now()}`,
                role: "assistant", content: result.answer || "ResearchRAG did not return an answer.",
                citations: result.citations || [],
            }]);
        } catch (error) {
            console.error("RAG query failed", error);
            setMessages((items) => [...items, {
                id: `error-${Date.now()}`, role: "assistant",
                content: error.response?.data?.detail || "Something went wrong while processing your question.",
                citations: [],
            }]);
        } finally {
            setLoading(false);
        }
    }

    return (
        <div className="app-shell">
            <Sidebar
                activeConversationId={conversationId}
                workspaceId={workspaceId}
                workspaces={workspaces}
                workspaceLoading={workspaceLoading}
                onWorkspaceChange={handleWorkspaceChange}
                onWorkspacesChange={handleWorkspaceListChange}
                onConversationSelect={loadConversation}
                onConversationCreated={handleConversationCreated}
                onDocuments={() => setPage("documents")}
                onMonitoring={() => setPage("monitoring")}
            />
            <main className="main-area">
                <header className="topbar">
                    <div className="topbar-title">
                        {page === "chat" ? "ResearchRAG" : page === "documents" ? "Documents" : "Monitoring"}
                    </div>
                    <div className="topbar-right">
                        {user?.email && <span className="user-email">{user.email}</span>}
                        <button className="logout-button" onClick={onLogout}>Logout</button>
                    </div>
                </header>
                {page === "chat" && <>
                    <ChatWindow messages={messages} loading={loading || workspaceLoading} />
                    <div className="chat-input-wrapper">
                        <ChatInput onSend={handleSend} disabled={loading || workspaceLoading || !workspaceId} />
                    </div>
                </>}
                {page === "documents" && <Documents workspaceId={workspaceId} />}
                {page === "monitoring" && <Monitoring />}
            </main>
        </div>
    );
}

export default Chat;
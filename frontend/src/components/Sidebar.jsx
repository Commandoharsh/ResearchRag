import { useEffect, useState } from "react";
import { Plus, MessageSquare, FileText, Activity, Trash2, Loader2, Layers, Pencil, X } from "lucide-react";
import { createConversation, getConversations, deleteConversation } from "../api/conversations";
import { createWorkspace, deleteWorkspace, renameWorkspace } from "../api/workspaces";

function Sidebar({ activeConversationId, workspaceId, workspaces, workspaceLoading,
    onWorkspaceChange, onWorkspacesChange, onConversationSelect, onConversationCreated,
    onDocuments, onMonitoring }) {
    const [conversations, setConversations] = useState([]);
    const [loading, setLoading] = useState(false);
    const [creating, setCreating] = useState(false);
    const [error, setError] = useState("");

    async function loadConversations() {
        if (!workspaceId) { setConversations([]); return; }
        try {
            setLoading(true);
            const items = await getConversations(workspaceId);
            setConversations(Array.isArray(items) ? items : []);
        } catch (err) {
            console.error(err);
            setError(err.response?.data?.detail || "Unable to load conversations.");
        } finally { setLoading(false); }
    }

    useEffect(() => { loadConversations(); }, [workspaceId]);

    async function handleNewConversation() {
        if (creating || !workspaceId) return;
        try {
            setCreating(true);
            const item = await createConversation("New Conversation", workspaceId);
            setConversations((items) => [item, ...items]);
            onConversationCreated(item);
        } catch (err) {
            setError(err.response?.data?.detail || "Could not create a conversation.");
        } finally { setCreating(false); }
    }

    async function handleDeleteConversation(event, id) {
        event.stopPropagation();
        if (!window.confirm("Delete this conversation and its messages?")) return;
        try {
            await deleteConversation(id, workspaceId);
            setConversations((items) => items.filter((item) => item.id !== id));
            if (activeConversationId === id) onConversationSelect(null);
        } catch (err) { setError(err.response?.data?.detail || "Could not delete conversation."); }
    }

    async function handleCreateWorkspace() {
        const name = window.prompt("Name your new workspace:");
        if (!name?.trim()) return;
        try {
            const item = await createWorkspace(name.trim());
            const next = [...workspaces, item];
            onWorkspacesChange(next);
            onWorkspaceChange(item.id);
        } catch (err) { setError(err.response?.data?.detail || "Could not create workspace."); }
    }

    async function handleRenameWorkspace() {
        const active = workspaces.find((item) => item.id === workspaceId);
        const name = window.prompt("Rename workspace:", active?.name || "");
        if (!name?.trim()) return;
        try {
            const item = await renameWorkspace(workspaceId, name.trim());
            onWorkspacesChange(workspaces.map((w) => w.id === item.id ? item : w));
        } catch (err) { setError(err.response?.data?.detail || "Could not rename workspace."); }
    }

    async function handleDeleteWorkspace() {
        const active = workspaces.find((item) => item.id === workspaceId);
        if (!active || !window.confirm(`Delete empty workspace "${active.name}"?`)) return;
        try {
            await deleteWorkspace(workspaceId);
            const next = workspaces.filter((item) => item.id !== workspaceId);
            onWorkspacesChange(next);
            if (next.length) onWorkspaceChange(next[0].id);
        } catch (err) { setError(err.response?.data?.detail || "Workspace must be empty before it can be deleted."); }
    }

    return (
        <aside className="sidebar">
            <div className="sidebar-header">
                <div className="brand">ResearchRAG</div>
                <button className="new-chat-button" onClick={handleNewConversation}
                    disabled={creating || !workspaceId} title="New conversation" aria-label="Create new conversation">
                    {creating ? <Loader2 size={20} className="spin" /> : <Plus size={21} />}
                </button>
            </div>
            <section className="sidebar-section workspace-switcher">
                <div className="sidebar-section-title"><Layers size={14} /> Workspaces</div>
                <select aria-label="Active workspace" value={workspaceId}
                    disabled={workspaceLoading || !workspaces.length}
                    onChange={(event) => onWorkspaceChange(event.target.value)}>
                    {workspaces.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                </select>
                <div className="workspace-actions">
                    <button type="button" onClick={handleCreateWorkspace}><Plus size={14} /> New</button>
                    <button type="button" onClick={handleRenameWorkspace} disabled={!workspaceId}><Pencil size={14} /> Rename</button>
                    <button type="button" onClick={handleDeleteWorkspace} disabled={!workspaceId || workspaces.length <= 1}><X size={14} /> Delete</button>
                </div>
            </section>
            {error && <div className="sidebar-error" role="alert">{error}</div>}
            <div className="sidebar-section">
                <div className="sidebar-section-title">Conversations</div>
                <div className="conversation-list">
                    {loading && <div className="sidebar-empty">Loading conversations...</div>}
                    {!loading && conversations.length === 0 && <div className="sidebar-empty">No conversations in this workspace.</div>}
                    {!loading && conversations.map((item) => (
                        <div key={item.id} className={`conversation-item ${activeConversationId === item.id ? "active" : ""}`}
                            onClick={() => onConversationSelect(item.id)} role="button" tabIndex={0}
                            onKeyDown={(event) => { if (event.key === "Enter") onConversationSelect(item.id); }}>
                            <MessageSquare size={16} />
                            <span className="conversation-title">{item.title || "Untitled conversation"}</span>
                            <button className="delete-conversation" onClick={(event) => handleDeleteConversation(event, item.id)}
                                title="Delete conversation" aria-label="Delete conversation"><Trash2 size={14} /></button>
                        </div>
                    ))}
                </div>
            </div>
            <div className="sidebar-bottom">
                <button className="sidebar-nav-button" onClick={onDocuments}><FileText size={18} /><span>Documents</span></button>
                <button className="sidebar-nav-button" onClick={onMonitoring}><Activity size={18} /><span>Monitoring</span></button>
            </div>
        </aside>
    );
}

export default Sidebar;
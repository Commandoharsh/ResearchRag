import apiClient from "./client";

export async function createConversation(title = "New Conversation", workspaceId) {
    const response = await apiClient.post("/conversations", { title, workspace_id: workspaceId });
    return response.data.conversation;
}

export async function getConversations(workspaceId) {
    const response = await apiClient.get("/conversations", { params: { workspace_id: workspaceId } });
    return response.data.conversations;
}

export async function getConversation(conversationId, workspaceId) {
    const response = await apiClient.get(`/conversations/${encodeURIComponent(conversationId)}`, { params: { workspace_id: workspaceId } });
    return response.data;
}

export async function deleteConversation(conversationId, workspaceId) {
    await apiClient.delete(`/conversations/${encodeURIComponent(conversationId)}`, { params: { workspace_id: workspaceId } });
}

export async function queryConversation(conversationId, question, workspaceId) {
    const response = await apiClient.post(
        `/conversations/${encodeURIComponent(conversationId)}/query`, { question }, { params: { workspace_id: workspaceId } }
    );
    return response.data;
}
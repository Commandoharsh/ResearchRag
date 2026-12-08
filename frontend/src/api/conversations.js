import apiClient from "./client";

export async function createConversation(title = "New Conversation", workspaceId) {
    const response = await apiClient.post("/conversations", { title, workspace_id: workspaceId });
    return response.data.conversation;
}

export async function getConversations(workspaceId) {
    const response = await apiClient.get("/conversations", { params: { workspace_id: workspaceId } });
    return response.data.conversations;
}

export async function getConversation(conversationId) {
    const response = await apiClient.get(`/conversations/${encodeURIComponent(conversationId)}`);
    return response.data;
}

export async function deleteConversation(conversationId) {
    await apiClient.delete(`/conversations/${encodeURIComponent(conversationId)}`);
}

export async function queryConversation(conversationId, question) {
    const response = await apiClient.post(
        `/conversations/${encodeURIComponent(conversationId)}/query`, { question }
    );
    return response.data;
}
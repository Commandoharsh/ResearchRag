import apiClient from "./client";

export async function getDocuments(workspaceId) {
    const response = await apiClient.get("/documents", { params: { workspace_id: workspaceId } });
    return response.data;
}

export async function deleteDocument(documentId, workspaceId) {
    const response = await apiClient.delete(`/documents/${encodeURIComponent(documentId)}`, {
        params: { workspace_id: workspaceId },
    });
    return response.data;
}
import apiClient from "./client";

export async function getDocuments() {
    const response = await apiClient.get("/documents");
    return response.data;
}

export async function deleteDocument(documentId) {
    const response = await apiClient.delete(
        `/documents/${encodeURIComponent(documentId)}`
    );
    return response.data;
}

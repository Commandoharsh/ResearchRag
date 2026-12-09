import apiClient from "./client";

export async function uploadDocument(file, workspaceId, onProgress) {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("workspace_id", workspaceId);
    const response = await apiClient.post("/index", formData, {
        onUploadProgress: (event) => {
            if (event.total && onProgress) onProgress(Math.round(event.loaded * 100 / event.total));
        },
    });
    return response.data;
}
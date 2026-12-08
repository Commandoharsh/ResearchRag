import apiClient from "./client";

export async function getWorkspaces() {
    const response = await apiClient.get("/workspaces");
    return response.data.workspaces || [];
}

export async function createWorkspace(name) {
    const response = await apiClient.post("/workspaces", { name });
    return response.data.workspace;
}

export async function renameWorkspace(id, name) {
    const response = await apiClient.patch(`/workspaces/${encodeURIComponent(id)}`, { name });
    return response.data.workspace;
}

export async function deleteWorkspace(id) {
    const response = await apiClient.delete(`/workspaces/${encodeURIComponent(id)}`);
    return response.data;
}

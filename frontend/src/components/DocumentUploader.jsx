import { useRef, useState } from "react";
import { Upload, FileText, X, CheckCircle2, AlertCircle } from "lucide-react";
import { uploadDocument } from "../api/upload";

const MAX_FILE_SIZE = 25 * 1024 * 1024;
const ACCEPTED = [".pdf", ".docx", ".txt", ".md", ".csv", ".xlsx", ".pptx"];

function DocumentUploader({ onUploaded, onUploadComplete, workspaceId }) {
    const inputRef = useRef(null);
    const [file, setFile] = useState(null);
    const [uploading, setUploading] = useState(false);
    const [progress, setProgress] = useState(0);
    const [error, setError] = useState("");
    const [success, setSuccess] = useState("");
    const [dragging, setDragging] = useState(false);

    function validateFile(selected) {
        if (!selected) return false;
        setError("");
        setSuccess("");
        const extension = selected.name.slice(selected.name.lastIndexOf(".")).toLowerCase();
        if (!ACCEPTED.includes(extension)) {
            setError("Supported formats: PDF, DOCX, TXT, MD, CSV, XLSX and PPTX.");
            return false;
        }
        if (selected.size > MAX_FILE_SIZE) {
            setError("File size must be less than 25 MB.");
            return false;
        }
        setFile(selected);
        setProgress(0);
        return true;
    }

    function clearFile() {
        setFile(null);
        setProgress(0);
        if (inputRef.current) inputRef.current.value = "";
    }

    async function handleUpload() {
        if (!file || uploading || !workspaceId) return;
        try {
            setUploading(true);
            setError("");
            setSuccess("");
            const filename = file.name;
            const result = await uploadDocument(file, workspaceId, setProgress);
            setSuccess(result.status === "queued"
                ? `${filename} uploaded and queued for indexing.`
                : `${filename} uploaded successfully.`);
            clearFile();
            const refresh = onUploadComplete || onUploaded;
            if (refresh) await refresh();
        } catch (err) {
            setError(err.response?.data?.detail || "Upload failed. Please try again.");
        } finally {
            setUploading(false);
        }
    }

    return (
        <div className="upload-card">
            <div className={`upload-dropzone ${dragging ? "upload-dragging" : ""} ${uploading ? "upload-disabled" : ""}`}
                onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
                onDragLeave={(e) => { e.preventDefault(); setDragging(false); }}
                onDrop={(e) => { e.preventDefault(); setDragging(false); if (!uploading) validateFile(e.dataTransfer.files?.[0]); }}
                onClick={() => !uploading && inputRef.current?.click()}
                role="button" tabIndex={0}
                onKeyDown={(e) => { if (!uploading && (e.key === "Enter" || e.key === " ")) inputRef.current?.click(); }}>
                <div className="upload-icon"><Upload size={27} /></div>
                <div className="upload-content">
                    <h3>Upload to this workspace</h3>
                    <p>Drag and drop a file here, or <span className="upload-browse">browse files</span></p>
                    <span className="upload-hint">PDF, DOCX, TXT, MD, CSV, XLSX or PPTX · Maximum 25 MB</span>
                </div>
                <input ref={inputRef} type="file" accept={ACCEPTED.join(",")} hidden
                    onChange={(e) => validateFile(e.target.files?.[0])} disabled={uploading} />
            </div>
            {file && <div className="upload-selected-file">
                <div className="upload-selected-info"><FileText size={20} /><div><strong>{file.name}</strong>
                    <span>{(file.size / (1024 * 1024)).toFixed(2)} MB</span></div></div>
                {!uploading && <button type="button" className="upload-remove-button" onClick={clearFile} aria-label="Remove selected file"><X size={17} /></button>}
            </div>}
            {uploading && <div className="upload-progress-container">
                <div className="upload-progress-label"><span>Uploading file...</span><strong>{progress}%</strong></div>
                <div className="upload-progress-track" role="progressbar" aria-valuenow={progress} aria-valuemin={0} aria-valuemax={100}>
                    <div className="upload-progress-fill" style={{ width: `${progress}%` }} />
                </div>
            </div>}
            {file && <button type="button" className="upload-button" onClick={handleUpload} disabled={uploading || !workspaceId}>
                {uploading ? "Uploading..." : "Upload file"}
            </button>}
            {error && <div className="upload-feedback upload-feedback-error"><AlertCircle size={17} /><span>{error}</span></div>}
            {success && <div className="upload-feedback upload-feedback-success"><CheckCircle2 size={17} /><span>{success}</span></div>}
        </div>
    );
}
export default DocumentUploader;

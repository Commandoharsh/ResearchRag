import { useEffect, useMemo, useState } from "react";
import {
    FileText,
    RefreshCw,
    Search,
    CheckCircle,
    Clock,
    XCircle,
    Files,
    Database,
    Trash2,
    Loader2,
    ShieldCheck,
} from "lucide-react";

import DocumentUploader from "../components/DocumentUploader";
import { deleteDocument, getDocuments } from "../api/documents";


function formatBytes(bytes) {
    if (!bytes || bytes <= 0) return "0 B";
    const units = ["B", "KB", "MB", "GB"];
    const index = Math.min(
        Math.floor(Math.log(bytes) / Math.log(1024)),
        units.length - 1
    );
    return `${(bytes / Math.pow(1024, index)).toFixed(1)} ${units[index]}`;
}

function formatDate(date) {
    if (!date) return "-";
    const parsed = new Date(date);
    return Number.isNaN(parsed.getTime()) ? "-" : parsed.toLocaleString();
}

function StatusBadge({ status }) {
    const normalized = String(status || "unknown").toLowerCase();
    const configurations = {
        uploaded: { icon: Clock, label: "Queued" },
        indexed: { icon: CheckCircle, label: "Indexed" },
        indexing: { icon: Clock, label: "Indexing" },
        failed: { icon: XCircle, label: "Failed" },
    };
    const configuration = configurations[normalized];
    const Icon = configuration?.icon;
    return (
        <span className={`document-status status-${normalized}`}>
            {Icon && <Icon size={14} />}
            {configuration?.label || normalized}
        </span>
    );
}

function StatCard({ title, value, icon: Icon, description }) {
    return (
        <div className="document-stat-card">
            <div className="document-stat-icon"><Icon size={21} /></div>
            <div className="document-stat-value">{value}</div>
            <div className="document-stat-title">{title}</div>
            <div className="document-stat-description">{description}</div>
        </div>
    );
}

function Documents({ workspaceId }) {
    const [documents, setDocuments] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [notice, setNotice] = useState("");
    const [search, setSearch] = useState("");
    const [statusFilter, setStatusFilter] = useState("all");
    const [deletingId, setDeletingId] = useState(null);

    async function loadDocuments(showLoading = true) {
        try {
            if (showLoading) setLoading(true);
            setError("");
            if (!workspaceId) { setDocuments([]); return; }\n            const data = await getDocuments(workspaceId);
            setDocuments(Array.isArray(data) ? data : data.documents || []);
        } catch (err) {
            console.error(err);
            setError(err.response?.data?.detail || "Failed to load your documents.");
        } finally {
            if (showLoading) setLoading(false);
        }
    }

    useEffect(() => { loadDocuments(); }, [workspaceId]);

    useEffect(() => {
        const hasPending = documents.some(
            (doc) => doc.status === "uploaded" || doc.status === "indexing"
        );
        if (!hasPending) return undefined;
        const timer = window.setInterval(() => loadDocuments(false), 3000);
        return () => window.clearInterval(timer);
    }, [documents]);

    async function handleDelete(document) {
        const confirmed = window.confirm(
            `Delete "${document.filename}"? This permanently removes the uploaded file and its indexed chunks from your knowledge base.`
        );
        if (!confirmed || deletingId) return;

        try {
            setDeletingId(document.id);
            setError("");
            setNotice("");
            await deleteDocument(document.id, workspaceId);
            setDocuments((current) => current.filter((item) => item.id !== document.id));
            setNotice(`"${document.filename}" was deleted successfully.`);
        } catch (err) {
            console.error(err);
            setError(
                err.response?.data?.detail ||
                "Could not delete this document. Please try again."
            );
        } finally {
            setDeletingId(null);
        }
    }

    const statistics = useMemo(() => {
        const indexed = documents.filter((doc) => doc.status === "indexed").length;
        const processing = documents.filter(
            (doc) => doc.status === "uploaded" || doc.status === "indexing"
        ).length;
        const failed = documents.filter((doc) => doc.status === "failed").length;
        const chunks = documents.reduce(
            (sum, doc) => sum + (Number(doc.chunk_count) || 0), 0
        );
        return { total: documents.length, indexed, processing, failed, chunks };
    }, [documents]);

    const filteredDocuments = useMemo(() => documents
        .filter((doc) => {
            const matchesSearch = String(doc.filename || "")
                .toLowerCase().includes(search.toLowerCase());
            const matchesStatus = statusFilter === "all" || doc.status === statusFilter;
            return matchesSearch && matchesStatus;
        })
        .sort((a, b) => new Date(b.updated_at || 0) - new Date(a.updated_at || 0)),
    [documents, search, statusFilter]);

    return (
        <div className="documents-page documents-page-enhanced">
            <div className="documents-header">
                <div>
                    <div className="documents-eyebrow"><ShieldCheck size={15} /> PRIVATE WORKSPACE</div>
                    <h1>Your workspace library</h1>
                    <p>Upload, monitor, search, and manage the documents in your knowledge base.</p>
                </div>
                <button className="refresh-button" onClick={() => loadDocuments()} disabled={loading}>
                    <RefreshCw size={17} className={loading ? "spin" : ""} />
                    Refresh
                </button>
            </div>

            <div className="document-stats-grid">
                <StatCard title="Your documents" value={statistics.total} icon={Files} description="Files in your library" />
                <StatCard title="Indexed" value={statistics.indexed} icon={CheckCircle} description="Ready for retrieval" />
                <StatCard title="Processing" value={statistics.processing} icon={Clock} description="Queued or indexing" />
                <StatCard title="Indexed chunks" value={statistics.chunks} icon={Database} description="Searchable passages" />
            </div>

            <DocumentUploader workspaceId={workspaceId} onUploaded={() => loadDocuments(false)} />

            {error && <div className="document-feedback error" role="alert">{error}</div>}
            {notice && <div className="document-feedback success" role="status">{notice}</div>}

            <div className="documents-toolbar">
                <div>
                    <h2>My documents</h2>
                    <p>{filteredDocuments.length} shown · {statistics.total} total</p>
                </div>
                <div className="document-filters">
                    <label className="document-search">
                        <Search size={17} />
                        <input
                            type="search"
                            placeholder="Search your files..."
                            value={search}
                            onChange={(event) => setSearch(event.target.value)}
                        />
                    </label>
                    <select
                        value={statusFilter}
                        onChange={(event) => setStatusFilter(event.target.value)}
                        aria-label="Filter documents by status"
                    >
                        <option value="all">All statuses</option>
                        <option value="uploaded">Queued</option>
                        <option value="indexed">Indexed</option>
                        <option value="indexing">Indexing</option>
                        <option value="failed">Failed</option>
                    </select>
                </div>
            </div>

            <section className="documents-card documents-card-enhanced">
                {loading ? (
                    <div className="documents-empty"><Loader2 className="spin" size={26} />Loading your library...</div>
                ) : filteredDocuments.length === 0 ? (
                    <div className="documents-empty">
                        <div className="documents-empty-icon"><FileText size={28} /></div>
                        <h3>{documents.length === 0 ? "Your library is empty" : "No matching documents"}</h3>
                        <p>{documents.length === 0
                            ? "Upload a supported file above to start asking questions in this workspace."
                            : "Try another filename or status filter."}</p>
                    </div>
                ) : (
                    <div className="documents-table-wrapper">
                        <table className="documents-table documents-table-enhanced">
                            <thead>
                                <tr>
                                    <th>Document</th>
                                    <th>Type</th>
                                    <th>Size</th>
                                    <th>Chunks</th>
                                    <th>Status</th>
                                    <th>Last updated</th>
                                    <th><span className="sr-only">Actions</span></th>
                                </tr>
                            </thead>
                            <tbody>
                                {filteredDocuments.map((document) => (
                                    <tr key={document.id}>
                                        <td>
                                            <div className="document-name">
                                                <span className="document-file-icon"><FileText size={18} /></span>
                                                <span className="document-name-text">
                                                    <strong title={document.filename}>{document.filename}</strong>
                                                    <small>{document.id.slice(0, 8)}</small>
                                                </span>
                                            </div>
                                        </td>
                                        <td>{(document.file_type || "PDF").toUpperCase()}</td>
                                        <td>{formatBytes(document.file_size)}</td>
                                        <td>{document.chunk_count ?? 0}</td>
                                        <td><StatusBadge status={document.status} /></td>
                                        <td>{formatDate(document.updated_at)}</td>
                                        <td>
                                            <button
                                                type="button"
                                                className="document-delete-button"
                                                onClick={() => handleDelete(document)}
                                                disabled={deletingId !== null}
                                                title={`Delete ${document.filename}`}
                                                aria-label={`Delete ${document.filename}`}
                                            >
                                                {deletingId === document.id
                                                    ? <Loader2 size={16} className="spin" />
                                                    : <Trash2 size={16} />}
                                                <span>{deletingId === document.id ? "Deleting" : "Delete"}</span>
                                            </button>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </section>
            <p className="document-privacy-note">
                <ShieldCheck size={15} /> Only documents uploaded by your account appear in this library.
            </p>
        </div>
    );
}

export default Documents;

import React from "react";
import { User, Bot, FileText, ExternalLink } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";


function linkifyCitationNodes(nodes, messageId) {
    if (Array.isArray(nodes)) {
        return nodes.flatMap((node, index) => {
            const linked = linkifyCitationNodes(node, messageId);
            return Array.isArray(linked)
                ? linked.map((item, childIndex) =>
                    React.isValidElement(item)
                        ? React.cloneElement(item, { key: `${index}-${childIndex}` })
                        : item
                )
                : [React.isValidElement(linked)
                    ? React.cloneElement(linked, { key: index })
                    : linked];
        });
    }
    if (typeof nodes === "string") {
        return nodes.split(/(\[SOURCE\s+\d+\])/gi).map((part, index) => {
            const match = part.match(/^\[SOURCE\s+(\d+)\]$/i);
            return match
                ? <a key={index} className="citation-inline" href={`#citation-${messageId}-${match[1]}`} title={`Open source ${match[1]}`}>{part}</a>
                : part;
        });
    }
    if (React.isValidElement(nodes) && nodes.props?.children) {
        return React.cloneElement(
            nodes,
            undefined,
            linkifyCitationNodes(nodes.props.children, messageId)
        );
    }
    return nodes;
}


function Message({ messageId = "message", role, content, citations = [] }) {
    const isUser = role === "user";
    const uniqueCitations = citations.filter(
        (citation, index, all) =>
            all.findIndex((item) => Number(item.source_id) === Number(citation.source_id)) === index
    );

    return (
        <div className={`message-row ${isUser ? "message-user" : "message-assistant"}`}>
            <div className="message-icon">{isUser ? <User size={17} /> : <Bot size={18} />}</div>
            <div className="message-body">
                <div className="message-role">{isUser ? "You" : "ResearchRAG"}</div>
                <div className="message-content">
                    {isUser ? (
                        <div className="user-message-text">{content}</div>
                    ) : (
                        <ReactMarkdown
                            remarkPlugins={[remarkGfm]}
                            components={{
                                p({ children }) {
                                    return <p>{linkifyCitationNodes(children, messageId)}</p>;
                                },
                                a({ href, children }) {
                                    return <a href={href} target="_blank" rel="noopener noreferrer">{children}</a>;
                                },
                                code({ children, className, ...props }) {
                                    return <code className={className} {...props}>{children}</code>;
                                },
                                table({ children }) {
                                    return <div className="markdown-table-wrapper"><table>{children}</table></div>;
                                },
                            }}
                        >
                            {String(content ?? "")}
                        </ReactMarkdown>
                    )}
                </div>

                {!isUser && uniqueCitations.length > 0 && (
                    <section className="citation-panel" aria-label="Answer sources">
                        <div className="citation-panel-heading">
                            <span><FileText size={16} /> Evidence used</span>
                            <span className="citation-count">{uniqueCitations.length} source{uniqueCitations.length === 1 ? "" : "s"}</span>
                        </div>
                        <div className="citation-cards">
                            {uniqueCitations.map((citation, index) => {
                                const sourceId = Number(citation.source_id) || index + 1;
                                return (
                                    <details
                                        className="citation-card"
                                        id={`citation-${messageId}-${sourceId}`}
                                        key={citation.chunk_id || sourceId}
                                    >
                                        <summary>
                                            <span className="citation-number">{sourceId}</span>
                                            <span className="citation-card-title">
                                                <strong>{citation.filename || citation.source || "Research document"}</strong>
                                                <small>{citation.page ? `Page ${citation.page}` : "Page unavailable"}</small>
                                            </span>
                                            <ExternalLink size={15} className="citation-open-icon" />
                                        </summary>
                                        {citation.excerpt && (
                                            <blockquote>
                                                {citation.excerpt}
                                                {citation.excerpt.length >= 420 ? "…" : ""}
                                            </blockquote>
                                        )}
                                        <div className="citation-card-meta">
                                            {citation.chunk_id && <code>{citation.chunk_id}</code>}
                                            {citation.score !== undefined && (
                                                <span>Relevance score {Number(citation.score).toFixed(3)}</span>
                                            )}
                                        </div>
                                    </details>
                                );
                            })}
                        </div>
                    </section>
                )}
            </div>
        </div>
    );
}

export default Message;

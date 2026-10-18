import { Link, useLocation, useNavigate } from "react-router-dom";
import { ArrowLeft, ArrowRight, FileText } from "lucide-react";
import type { Analytics, Doc } from "./api";
import { studyLink, sourceLink } from "./quiz";

export default function Source({
  docs,
  stats,
}: {
  docs: Doc[];
  stats: Analytics | null;
}) {
  const query = new URLSearchParams(useLocation().search),
    navigate = useNavigate();
  const doc = docs.find((d) => d.id === Number(query.get("document")));
  const requested = Number(query.get("page") || 1),
    topic = query.get("topic") || undefined;
  if (!doc)
    return (
      <section className="empty panel">
        <FileText size={32} />
        <h1>Source document not found</h1>
        <p>
          Choose a document from your library to review its extracted pages.
        </p>
        <Link className="button secondary" to="/documents">
          Open document library
        </Link>
      </section>
    );
  const page =
    Number.isInteger(requested) &&
    requested >= 1 &&
    requested <= doc.pages.length
      ? requested
      : 1;
  const performance = stats?.topics.find(
    (t) => t.document_id === doc.id && t.topic === topic,
  );
  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">SOURCE EVIDENCE</div>
          <h1>{doc.title}</h1>
          <p>
            {doc.demo ? "Curated demo notes" : "Uploaded PDF text"} · Page{" "}
            {page} of {doc.pages.length}
          </p>
        </div>
        <Link className="button secondary" to="/documents">
          <ArrowLeft size={15} /> Library
        </Link>
      </div>
      <div className="notice">
        This is extracted page text, not the original PDF layout. Original PDF
        files are not retained. Empty or scanned pages may have no extractable
        text.
      </div>
      {performance && performance.recent_accuracy < 70 && (
        <div className="notice weak-notice">
          REVIEW NEXT · {topic}: {performance.recent_accuracy.toFixed(0)}%
          across the last {performance.recent_total} answers. Review the source
          before retrying.
        </div>
      )}
      <div className="context-links">
        <Link
          className="button secondary"
          to={studyLink("/concepts", doc.id, topic)}
        >
          Explore concepts
        </Link>
        <Link
          className="button secondary"
          to={studyLink("/quiz", doc.id, topic)}
        >
          Practice {topic ? "topic" : "these notes"}
        </Link>
        {topic && (
          <Link
            className="button secondary"
            to={studyLink("/discover", doc.id, topic)}
          >
            Discover Resources
          </Link>
        )}
      </div>
      <section className="panel source-reader">
        <div className="source-toolbar">
          <label className="select-label">
            Source page
            <select
              value={page}
              onChange={(e) =>
                navigate(sourceLink(doc.id, Number(e.target.value), topic))
              }
            >
              {doc.pages.map((_, i) => (
                <option key={i} value={i + 1}>
                  Page {i + 1}
                </option>
              ))}
            </select>
          </label>
          <div className="button-row">
            <button
              className="button secondary"
              disabled={page <= 1}
              onClick={() => navigate(sourceLink(doc.id, page - 1, topic))}
            >
              <ArrowLeft size={15} /> Previous
            </button>
            <button
              className="button secondary"
              disabled={page >= doc.pages.length}
              onClick={() => navigate(sourceLink(doc.id, page + 1, topic))}
            >
              Next page <ArrowRight size={15} />
            </button>
          </div>
        </div>
        {requested !== page && (
          <p role="status">That page is unavailable. Showing page 1.</p>
        )}
        <h2>Page {page}</h2>
        <pre tabIndex={0} aria-label={`Extracted source text, page ${page}`}>
          {doc.pages[page - 1]?.trim()
            ? doc.pages[page - 1]
            : "No extractable text on this page."}
        </pre>
      </section>
    </>
  );
}

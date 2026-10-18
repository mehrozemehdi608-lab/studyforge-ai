export const canSubmit = (ids: string[], answers: Record<string, number>) =>
  ids.length > 0 && ids.every((id) => Number.isInteger(answers[id]));
export const formatScore = (score: number, attempts: number) =>
  attempts ? `${score}%` : "—";

export function studyLink(
  path: string,
  documentId?: number | null,
  topic?: string,
) {
  const query = new URLSearchParams();
  if (documentId) query.set("document", String(documentId));
  if (topic && documentId) query.set("topic", topic);
  return path + (query.size ? "?" + query.toString() : "");
}

export function sourceLink(documentId: number, page: number, topic?: string) {
  return studyLink("/source", documentId, topic) + `&page=${page}`;
}

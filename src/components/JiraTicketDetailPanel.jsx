import { useState, useEffect } from 'react';
import { JIRA_DETAIL_FIELD_ORDER, formatJiraFieldLabel, formatJiraFieldValue } from '../data/jiraTicketDisplay';
import styles from './JiraTicketDetailPanel.module.css';

const STATUS_LABEL = {
  open: 'Open',
  inprogress: 'In progress',
  review: 'In review',
  closed: 'Closed',
  critical: 'Critical',
};

function statusBadgeLabel(s) {
  if (s == null || s === '') return null;
  const k = String(s).toLowerCase();
  if (STATUS_LABEL[k]) return STATUS_LABEL[k];
  return String(s).replace(/_/g, ' ');
}

/**
 * Renders a selected Jira row from public.jira_tickets (see mapRowToJiraDetail in jiraTicketsApi).
 */
export default function JiraTicketDetailPanel({ detail, ticketIdLabel, hasSearch }) {
  const [appendDone, setAppendDone] = useState(false);
  useEffect(() => { setAppendDone(false); }, [ticketIdLabel]);
  if (!detail) {
    return (
      <div className={styles.card} aria-label="Jira ticket details">
        <header className={styles.header}>
          {/* <p className={styles.eyebrow}>Jira issue</p> */}
          <h2 className={styles.headingEmpty}>No issue selected</h2>
        </header>
        <div className={styles.emptyState}>
          <JiraEmptyGlyph className={styles.emptyGlyph} />
          <p className={styles.emptyText}>
            {hasSearch
              ? 'Choose a row in the Jira list, or clear search to see the full list.'
              : 'Choose a ticket in the Jira list on the right to load fields here.'}
          </p>
          {hasSearch ? <p className={styles.hint}>Search matches keys, summary, labels, and other fields.</p> : null}
        </div>
      </div>
    );
  }

  const rows = JIRA_DETAIL_FIELD_ORDER.map((key) => ({
    key,
    label: formatJiraFieldLabel(key),
    value: formatJiraFieldValue(detail[key], key),
  }));

  const statusText = statusBadgeLabel(detail.status);
  const summary = detail.summary ? String(detail.summary).trim() : '';

  return (
    <div className={styles.card} aria-label="Jira ticket details">
      <header className={styles.headerSelected}>
        {/* <p className={styles.eyebrowLine}>Jira issue</p> */}
        <div className={styles.headerBody}>
          <div className={styles.headerLeft}>
            <div className={styles.issueIdRow}>
              {ticketIdLabel ? (
                <span className={styles.issueKey}>{ticketIdLabel}</span>
              ) : null}
              {summary ? <p className={styles.issueSummary}>{summary}</p> : null}
            </div>
          </div>
          <div className={styles.statusGroup}>
            {statusText ? (
              <span className={styles.statusPill} title="Status">
                {statusText}
              </span>
            ) : null}
            {statusText === 'Closed' && !appendDone && (
              <button
                className={styles.appendBtn}
                onClick={() => setAppendDone(true)}
              >
                + Similar
              </button>
            )}
            {appendDone && (
              <span className={styles.appendMsg}>Similar tickets appended to comments</span>
            )}
          </div>
        </div>
      </header>
      <div className={styles.tableWrap}>
        <table className={styles.table}>
          <tbody>
            {rows.map((r) => (
              <tr key={r.key}>
                <th scope="row">{r.label}</th>
                <td
                  className={r.key === 'description' ? styles.multiLine : undefined}
                >
                  {r.value}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function JiraEmptyGlyph({ className }) {
  return (
    <svg className={className} viewBox="0 0 48 48" width="40" height="40" aria-hidden>
      <path
        fill="currentColor"
        d="M14 6h20a2 2 0 0 1 2 2v2h-24V8a2 2 0 0 1 2-2z"
        opacity="0.35"
      />
      <rect
        x="6"
        y="10"
        width="36"
        height="32"
        rx="2.5"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        opacity="0.55"
      />
      <path
        d="M6 18h36M14 10v-4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v4"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        opacity="0.55"
      />
      <rect x="14" y="24" width="20" height="2.5" rx="1" fill="currentColor" opacity="0.2" />
      <rect x="14" y="30" width="16" height="2.5" rx="1" fill="currentColor" opacity="0.2" />
    </svg>
  );
}

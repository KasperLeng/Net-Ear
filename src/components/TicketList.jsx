import { STATUSES, PRIORITIES } from '../data/mockData';
import styles from './TicketList.module.css';

function StatusPill({ status }) {
  const s = STATUSES[status] || STATUSES.open;
  return (
    <span
      className={styles.statusPill}
      style={{ background: s.bg, color: s.color }}
    >
      {s.label}
    </span>
  );
}

function TicketItem({ ticket, selected, onSelect }) {
  const maxAge = 45;
  const fillPct = Math.min(100, (ticket.created / maxAge) * 100);
  const ageLabel = ticket.created === 1 ? '1 day ago' : `${ticket.created} days ago`;
  const statusLabel = (STATUSES[ticket.status] || STATUSES.open).label;

  return (
    <button
      type="button"
      role="listitem"
      className={`${styles.ticketItem} ${selected ? styles.selected : ''}`}
      onClick={() => onSelect(ticket.id)}
      aria-pressed={selected}
      aria-label={`${ticket.id}: ${ticket.title}. ${ticket.type}, ${statusLabel}, ${ageLabel}`}
    >
      <span className={styles.ticketId}>{ticket.id}</span>
      <span className={styles.ticketTitle} title={ticket.title}>{ticket.title}</span>
      <span className={styles.ticketMeta}>
        <span
          className={styles.priorityDot}
          style={{ background: PRIORITIES[ticket.priority] }}
          title={`Priority: ${ticket.priority}`}
          aria-hidden
        />
        <StatusPill status={ticket.status} />
        <span className={styles.ageLabel}>{ageLabel}</span>
      </span>
      <span className={styles.ageBarBg} aria-hidden>
        <span
          className={styles.ageBarFill}
          style={{ width: `${fillPct}%`, opacity: 0.3 + (fillPct / 100) * 0.7 }}
        />
      </span>
    </button>
  );
}

export default function TicketList({ tickets, selectedId, onSelect, hasSearch }) {
  if (tickets.length === 0) {
    return (
      <div className={styles.emptyWrap}>
        <p className={styles.emptyTitle}>No tickets match</p>
        <p className={styles.emptyBody}>
          {hasSearch
            ? 'Try different keywords, or clear the search box above.'
            : 'Try choosing All in the chart filters, or switch the header filter (Type, Status, Component).'}
        </p>
      </div>
    );
  }

  return (
    <div
      className={styles.scroll}
      role="list"
      aria-label="Ticket list"
    >
      {tickets.map(t => (
        <TicketItem
          key={t.id}
          ticket={t}
          selected={selectedId === t.id}
          onSelect={onSelect}
        />
      ))}
    </div>
  );
}

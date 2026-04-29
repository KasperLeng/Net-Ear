import { useState } from 'react';
import { createJiraTicket } from './jiraCreateApi';
import styles from './CreateTicketModal.module.css';

const PRIORITIES = [
  'Showstopper (P0)',
  'Blocker (P1)',
  'Critical (P2)',
  'Major (P3)',
  'Minor (P4)',
];

export default function CreateTicketModal({ post, onClose }) {
  const [summary, setSummary] = useState(post.title || '');
  const [description, setDescription] = useState(post.body || post.preview || '');
  const [priority, setPriority] = useState('Critical (P2)');
  const [status, setStatus] = useState('idle'); // idle | loading | success | error
  const [errorMsg, setErrorMsg] = useState('');
  const [createdKey, setCreatedKey] = useState('');

  async function handleSubmit(e) {
    e.preventDefault();
    setStatus('loading');
    try {
      const result = await createJiraTicket({
        summary,
        description,
        priority,
        issue_from: 'Customer Post Launch',
      });
      setCreatedKey(result.ticket?.key || '');
      setStatus('success');
    } catch (err) {
      setErrorMsg(err.message);
      setStatus('error');
    }
  }

  return (
    <div className={styles.backdrop} onMouseDown={onClose}>
      <div className={styles.modal} onMouseDown={e => e.stopPropagation()}>
        <div className={styles.header}>
          <h2 className={styles.title}>Create Jira Ticket</h2>
          <button className={styles.closeBtn} onClick={onClose} aria-label="Close">✕</button>
        </div>

        {status === 'success' ? (
          <div className={styles.successBody}>
            <span className={styles.successIcon}>✓</span>
            <p className={styles.successText}>
              {createdKey ? `Ticket ${createdKey} created!` : 'Ticket created successfully'}
            </p>
            <button className={styles.doneBtn} onClick={onClose}>Done</button>
          </div>
        ) : (
          <form onSubmit={handleSubmit}>
            <div className={styles.body}>
              <label className={styles.label}>
                Summary
                <input
                  className={styles.input}
                  value={summary}
                  onChange={e => setSummary(e.target.value)}
                  required
                />
              </label>

              <label className={styles.label}>
                Description
                <textarea
                  className={styles.textarea}
                  value={description}
                  onChange={e => setDescription(e.target.value)}
                  rows={5}
                />
              </label>

              <label className={styles.label}>
                Priority
                <select
                  className={styles.select}
                  value={priority}
                  onChange={e => setPriority(e.target.value)}
                >
                  {PRIORITIES.map(p => (
                    <option key={p} value={p}>{p}</option>
                  ))}
                </select>
              </label>

              {status === 'error' && (
                <p className={styles.errorMsg}>{errorMsg}</p>
              )}
            </div>

            <div className={styles.footer}>
              <button type="button" className={styles.cancelBtn} onClick={onClose}>
                Cancel
              </button>
              <button
                type="submit"
                className={styles.submitBtn}
                disabled={status === 'loading'}
              >
                {status === 'loading' ? 'Creating…' : 'Create Ticket'}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}

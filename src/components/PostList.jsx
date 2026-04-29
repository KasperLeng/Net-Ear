import { useState, useEffect } from 'react';
import { formatSourceLabel } from '../data/socialData';
import styles from './PostList.module.css';
import CreateTicketModal from '../features/createTicket/CreateTicketModal';

function truncate(text, max = 220) {
  if (!text || typeof text !== 'string') return '';
  const t = text.replace(/\s+/g, ' ').trim();
  if (t.length <= max) return t;
  return `${t.slice(0, max).trim()}…`;
}

export default function PostList({ posts, selectedId, onSelect, hasSearch }) {
  const [contextMenu, setContextMenu] = useState(null); // { x, y, post }
  const [modalPost, setModalPost] = useState(null);

  useEffect(() => {
    if (!contextMenu) return;
    const close = () => setContextMenu(null);
    const onKey = (e) => { if (e.key === 'Escape') close(); };
    document.addEventListener('mousedown', close);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', close);
      document.removeEventListener('keydown', onKey);
    };
  }, [contextMenu]);

  if (!posts.length) {
    return (
      <div className={styles.emptyWrap}>
        <p className={styles.emptyTitle}>No posts match</p>
        <p className={styles.emptyBody}>
          {hasSearch
            ? 'Try different keywords, or clear the search box above.'
            : 'Try choosing All in the filters, or switch Model, Issue, Source, or Thread in the header.'}
        </p>
      </div>
    );
  }

  return (
    <>
      <div className={styles.scroll} role="list" aria-label="Posts and threads">
        {posts.map((post, index) => (
          <article
            key={`${post.id}-${index}`}
            className={`${styles.card} ${selectedId === post.id ? styles.selected : ''}`}
            role="listitem"
            onContextMenu={(e) => {
              e.preventDefault();
              setContextMenu({ x: e.clientX, y: e.clientY, post });
            }}
          >
            <div className={styles.cardTop}>
              <span className={styles.sourceBadge}>{formatSourceLabel(post.source)}</span>
              {post.tag ? (
                <span className={styles.modelBadge}>{String(post.tag).replace(/^mr/i, 'MR')}</span>
              ) : null}
              {post.solved ? <span className={styles.solvedBadge}>Solved</span> : null}
              <a
                className={styles.openLink}
                href={post.url}
                target="_blank"
                rel="noopener noreferrer"
                onClick={e => e.stopPropagation()}
              >
                Open thread
              </a>
              <button
                type="button"
                className={styles.createTicketBtn}
                onClick={(e) => {
                  e.stopPropagation();
                  setModalPost(post);
                }}
                title="Create Jira ticket from this post"
              >
                + Ticket
              </button>
            </div>
            <button
              type="button"
              className={styles.selectBtn}
              onClick={() => onSelect(post.id)}
              aria-pressed={selectedId === post.id}
              aria-label={`${post.title}. ${formatSourceLabel(post.source)}. ${post.comments || 0} comments.`}
            >
              <span className={styles.title}>{post.title}</span>
              <span className={styles.preview}>{truncate(post.preview || post.body)}</span>
              <span className={styles.meta}>
                <span>{post.author || 'Unknown'}</span>
                <span aria-hidden>·</span>
                <span>{post.date || '—'}</span>
                <span aria-hidden>·</span>
                <span>{post.views != null ? `${post.views} views` : '—'}</span>
                <span aria-hidden>·</span>
                <span>
                  {post.comments != null ? `${post.comments} comments` : '0 comments'}
                </span>
                {Array.isArray(post.replies) && post.replies.length > 0 ? (
                  <>
                    <span aria-hidden>·</span>
                    <span>{post.replies.length} scraped replies</span>
                  </>
                ) : null}
              </span>
            </button>
          </article>
        ))}
      </div>

      {contextMenu && (
        <div
          className={styles.contextMenu}
          style={{ top: contextMenu.y, left: contextMenu.x }}
          onMouseDown={e => e.stopPropagation()}
        >
          <button
            className={styles.contextMenuItem}
            onClick={() => {
              setModalPost(contextMenu.post);
              setContextMenu(null);
            }}
          >
            + Create Jira Ticket
          </button>
        </div>
      )}

      {modalPost && (
        <CreateTicketModal
          post={modalPost}
          onClose={() => setModalPost(null)}
        />
      )}
    </>
  );
}

import { useEffect, useId, useRef } from 'react';
import { createPortal } from 'react-dom';
import { formatSourceLabel, getPostFullText } from '../data/socialData';
import styles from './CommentModal.module.css';

/**
 * Centered read-only view of a post/comment’s full text (from `body` or `preview`).
 */
export default function CommentModal({ post, onClose }) {
  const titleId = useId();
  const closeRef = useRef(null);

  useEffect(() => {
    if (!post) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      document.body.style.overflow = prev;
    };
  }, [post]);

  useEffect(() => {
    if (!post) return;
    closeRef.current?.focus();
  }, [post]);

  useEffect(() => {
    if (!post) return;
    const onKey = (e) => {
      if (e.key === 'Escape') onClose();
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [post, onClose]);

  if (!post) return null;

  const text = getPostFullText(post);
  const hasUrl = typeof post.url === 'string' && post.url.length > 0;

  return createPortal(
    <div
      className={styles.backdrop}
      role="presentation"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className={styles.panel}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
      >
        <div className={styles.head}>
          <div className={styles.headText}>
            <p className={styles.eyebrow}>Full text</p>
            <h2 className={styles.title} id={titleId}>
              {post.title || 'Post'}
            </h2>
            <p className={styles.subline}>
              {formatSourceLabel(post.source)} · {post.author || 'Unknown author'}
            </p>
          </div>
          <button
            ref={closeRef}
            type="button"
            className={styles.close}
            onClick={onClose}
            aria-label="Close"
          >
            ×
          </button>
        </div>
        <div className={styles.body}>
          {text || (
            <span className={styles.hint}>No text is stored for this post in the current data.</span>
          )}
        </div>
        {hasUrl ? (
          <div className={styles.footer}>
            <a
              className={styles.link}
              href={post.url}
              target="_blank"
              rel="noopener noreferrer"
            >
              Open original thread
            </a>
          </div>
        ) : null}
      </div>
    </div>,
    document.body
  );
}

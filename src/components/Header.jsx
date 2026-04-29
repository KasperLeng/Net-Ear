import styles from './Header.module.css';

export default function Header({ search, onSearch }) {
  return (
    <header className={styles.header}>
      <div className={styles.logoArea}>
        <div className={styles.logoBox}>NET-EAR</div>
        {/* <div></div> */}
      </div>

      <div className={styles.searchArea}>
        <div className={styles.searchWrapper}>
          <span className={styles.searchIcon} aria-hidden>&#128269;</span>
          <input
            id="ticket-search"
            className={styles.searchInput}
            type="search"
            placeholder="Search Jira keys, posts, authors, models, or issues"
            aria-label="Search Jira tickets and posts — filters the ticket list and matches forum threads"
            value={search}
            onChange={e => onSearch(e.target.value)}
            autoComplete="off"
            spellCheck={false}
          />
          {search ? (
            <button
              type="button"
              className={styles.clearBtn}
              onClick={() => onSearch('')}
              aria-label="Clear search"
            >
              &#x2715;
            </button>
          ) : null}
        </div>
      </div>

      <div className={styles.headerRight} aria-label="Session">
        {/* <span className={styles.filterHint} title="Use the chart source chips: All, NETGEAR Forum, or Reddit — counts show matches for your search">
          Source filter on chart
        </span> */}
        <div className={styles.avatar} title="Signed in as JD" aria-hidden>
          N
        </div>
      </div>
    </header>
  );
}

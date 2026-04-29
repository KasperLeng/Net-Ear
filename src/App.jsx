import { useState, useMemo, useEffect } from 'react';
import Header from './components/Header';
import JiraTicketDetailPanel from './components/JiraTicketDetailPanel';
import PostList from './components/PostList';
import CommentModal from './components/CommentModal';
import TicketList from './components/TicketList';
import SentimentChart from './components/SentimentChart';
import KeywordPie from './components/KeywordPie';
import { mockTickets } from './data/mockData';
import { fetchPostsFromSupabase } from './data/socialPostsApi';
import { fetchJiraTicketsFromSupabase } from './data/jiraTicketsApi';
import { formatSupabaseFetchError } from './data/supabaseErrors';
import { isSupabaseConfigured } from './lib/supabaseClient';
import { filterJiraTicketsBySearch } from './data/jiraTicketDisplay';
import {
  getStaticSocialData,
  deriveSummaryFromPosts,
  getSourceFilterGroups,
  getSourceFilterCounts,
  getPostsAfterSearch,
  filterPosts,
  issueFrequencyFromPosts,
  topIssuesPieData,
} from './data/socialData';
import styles from './App.module.css';

const POST_FILTER_GROUP = 'source';
const SOURCE_FILTER_GROUPS = getSourceFilterGroups();

export default function App() {
  const supabaseConfigured = isSupabaseConfigured();

  const [socialPosts, setSocialPosts] = useState(() =>
    supabaseConfigured ? [] : getStaticSocialData().posts
  );
  const [jiraTickets, setJiraTickets] = useState(() =>
    supabaseConfigured ? [] : mockTickets
  );

  const [bulkLoading, setBulkLoading] = useState(supabaseConfigured);
  const [socialLoadError, setSocialLoadError] = useState(null);
  const [jiraLoadError, setJiraLoadError] = useState(null);

  const [search, setSearch] = useState('');
  /** Source filter: Issue categories chart + main thread list (search also applies). */
  const [issueSourceFilter, setIssueSourceFilter] = useState('All');
  const [selectedPostId, setSelectedPostId] = useState(null);
  const [selectedTicketId, setSelectedTicketId] = useState(null);
  const [fullTextPost, setFullTextPost] = useState(null);

  useEffect(() => {
    if (!supabaseConfigured) return;

    let cancelled = false;
    (async () => {
      const [postsResult, jiraResult] = await Promise.allSettled([
        fetchPostsFromSupabase(),
        fetchJiraTicketsFromSupabase(),
      ]);

      if (cancelled) return;

      if (postsResult.status === 'fulfilled') {
        setSocialPosts(postsResult.value);
        setSocialLoadError(null);
      } else {
        setSocialPosts(getStaticSocialData().posts);
        setSocialLoadError(formatSupabaseFetchError(postsResult.reason));
      }

      if (jiraResult.status === 'fulfilled') {
        setJiraTickets(jiraResult.value);
        setJiraLoadError(null);
      } else {
        setJiraTickets(mockTickets);
        setJiraLoadError(formatSupabaseFetchError(jiraResult.reason));
      }

      setBulkLoading(false);
    })();

    return () => {
      cancelled = true;
    };
  }, [supabaseConfigured]);

  const jiraTicketsForList = useMemo(() => {
    const filtered = filterJiraTicketsBySearch(jiraTickets, search);
    return [...filtered].sort((a, b) => b.created - a.created);
  }, [jiraTickets, search]);

  const selectedJiraTicket = useMemo(
    () => jiraTickets.find(t => t.id === selectedTicketId) ?? null,
    [jiraTickets, selectedTicketId]
  );

  const summary = useMemo(() => deriveSummaryFromPosts(socialPosts), [socialPosts]);

  const filteredPosts = useMemo(
    () =>
      filterPosts(socialPosts, {
        search,
        filterGroup: POST_FILTER_GROUP,
        activeFilter: issueSourceFilter,
      }),
    [socialPosts, search, issueSourceFilter]
  );

  const sourceChipCounts = useMemo(
    () => getSourceFilterCounts(socialPosts, search),
    [socialPosts, search]
  );

  const issueChartPosts = useMemo(() => {
    const list = getPostsAfterSearch(socialPosts, search);
    if (issueSourceFilter === 'All') return list;
    return list.filter(p => p.source === issueSourceFilter);
  }, [socialPosts, search, issueSourceFilter]);

  const issueBars = useMemo(
    () => issueFrequencyFromPosts(issueChartPosts, 8),
    [issueChartPosts]
  );
  const pieIssues = useMemo(() => topIssuesPieData(summary, 6), [summary]);

  const totalPosts = socialPosts.length;
  const shownCount = filteredPosts.length;

  return (
    <>
      <Header search={search} onSearch={setSearch} />
      <CommentModal post={fullTextPost} onClose={() => setFullTextPost(null)} />

      {bulkLoading && (
        <div className={styles.syncBar} role="status" aria-live="polite">
          Loading comments and Jira tickets from Supabase…
        </div>
      )}
      {(socialLoadError || jiraLoadError) && (
        <div className={styles.errorBar} role="alert">
          {socialLoadError && (
            <div>Comments / posts: {socialLoadError} Showing offline sample data for posts.</div>
          )}
          {jiraLoadError && (
            <div>Jira: {jiraLoadError} Showing sample Jira tickets.</div>
          )}
        </div>
      )}

      <main className={styles.layout} aria-label="Jira and social posts dashboard">
        <div className={styles.leftCol}>
          <div className={styles.volumeArea}>
            <JiraTicketDetailPanel
              detail={selectedJiraTicket?.detail ?? null}
              ticketIdLabel={selectedJiraTicket?.id ?? null}
              hasSearch={!!search.trim()}
            />
          </div>

          <div className={styles.bottomRow}>
            <div className={styles.sentimentArea}>
              <SentimentChart
                data={issueBars}
                title="Issue categories"
                badge="Tagged posts"
                filterGroup="source"
                activeFilter={issueSourceFilter}
                onFilterChange={setIssueSourceFilter}
                filterGroups={SOURCE_FILTER_GROUPS}
                chipCounts={sourceChipCounts}
              />
            </div>
            <div className={styles.pieArea}>
              <KeywordPie data={pieIssues} />
            </div>
          </div>
        </div>

        <div className={styles.rightCol}>
          <section className={styles.panel} aria-label="Jira tickets">
            <div className={styles.card}>
              <div className={styles.cardHeader}>
                <div>
                  <h2 className={styles.cardHeading}>Jira tickets</h2>
                  <p className={styles.cardSubtitle}>
                    {jiraTicketsForList.length} tickets · search filters this list
                  </p>
                </div>
                <span className={styles.badge}>Backlog age</span>
              </div>
              <TicketList
                tickets={jiraTicketsForList}
                selectedId={selectedTicketId}
                onSelect={setSelectedTicketId}
                hasSearch={!!search.trim()}
              />
            </div>
          </section>

          <section className={styles.panel} aria-label="Forum and Reddit threads">
            <div className={styles.card}>
              <div className={styles.cardHeader}>
                <div>
                  <h2 className={styles.cardHeading}>Threads & comments</h2>
                  <p className={styles.cardSubtitle} aria-live="polite">
                    {shownCount === totalPosts
                      ? `All ${totalPosts} posts · most views first`
                      : `${shownCount} of ${totalPosts} posts · most views first`}
                  </p>
                </div>
                <span className={styles.badge}>
                  {supabaseConfigured ? 'Supabase' : 'Sample JSON'}
                </span>
              </div>
              {/* <p className={styles.feedHint}>
                Search and the source chips (above) apply to this feed. Counts on each chip reflect your search, before that source filter.
              </p> */}
              <div className={styles.feedBody}>
                <PostList
                  posts={filteredPosts}
                  selectedId={selectedPostId}
                  onSelect={setSelectedPostId}
                  onViewFullText={setFullTextPost}
                  hasSearch={!!search.trim()}
                />
              </div>
            </div>
          </section>
        </div>
      </main>
    </>
  );
}

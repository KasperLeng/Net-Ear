export const STATUSES = {
  open:       { label: 'Open',        bg: '#1e4d8c', color: '#5aa3f5' },
  inprogress: { label: 'In Progress', bg: '#2d4a1e', color: '#7ed44e' },
  review:     { label: 'In Review',   bg: '#4a381e', color: '#f5a623' },
  closed:     { label: 'Closed',      bg: '#2a3d5c', color: '#8899bb' },
  critical:   { label: 'Critical',    bg: '#ebe4e6', color: '#8b6570' },
};

export const PRIORITIES = {
  critical: '#a07872',
  high:     '#f5a623',
  medium:   '#5aa3f5',
  low:      '#5c6b80',
};

export const FILTER_GROUPS = {
  type:      ['All', 'Bug', 'Feature', 'Task'],
  status:    ['All', 'Open', 'In Progress', 'In Review', 'Closed', 'Critical'],
  component: ['All', 'Firmware', 'WiFi', 'Backend', 'Mobile', 'NAS', 'Switch', 'Docs'],
};

const MOCK_JIRA_ROWS = [
  { id: 'NTG-1041', title: 'Router firmware v3.1.2 causes WiFi 6 drop on RAX200',        status: 'critical',   priority: 'critical', created: 45, component: 'Firmware', type: 'Bug'     },
  { id: 'NTG-1038', title: 'SOAP API endpoint /admin/login.cgi returns 500 under load',   status: 'inprogress', priority: 'high',     created: 38, component: 'Backend',  type: 'Bug'     },
  { id: 'NTG-1035', title: 'ProSAFE Plus switch VLAN config not persisting after reboot', status: 'open',       priority: 'high',     created: 32, component: 'Switch',   type: 'Bug'     },
  { id: 'NTG-1029', title: 'Orbi RBK863S satellite disconnects after DFS channel change', status: 'review',     priority: 'medium',   created: 28, component: 'WiFi',     type: 'Bug'     },
  { id: 'NTG-1025', title: 'Add WPA3-Enterprise support for WAX620 access point',         status: 'open',       priority: 'medium',   created: 21, component: 'WiFi',     type: 'Feature' },
  { id: 'NTG-1020', title: 'Nighthawk app v4.2 crashes on Android 14 devices',            status: 'inprogress', priority: 'high',     created: 18, component: 'Mobile',   type: 'Bug'     },
  { id: 'NTG-1017', title: 'QoS bandwidth throttling not applying to guest network',      status: 'open',       priority: 'medium',   created: 15, component: 'Firmware', type: 'Bug'     },
  { id: 'NTG-1014', title: 'Implement DHCP lease reservation export feature',             status: 'review',     priority: 'low',      created: 12, component: 'Backend',  type: 'Feature' },
  { id: 'NTG-1011', title: 'ReadyNAS RN214 NFS mount latency spikes during backup',       status: 'inprogress', priority: 'high',     created: 9,  component: 'NAS',      type: 'Bug'     },
  { id: 'NTG-1008', title: 'Update SSL certificate handling for cloud sync endpoint',     status: 'closed',     priority: 'low',      created: 7,  component: 'Backend',  type: 'Task'    },
  { id: 'NTG-1005', title: 'WAX206 DFS channel radar false-positive detection',           status: 'open',       priority: 'critical', created: 5,  component: 'WiFi',     type: 'Bug'     },
  { id: 'NTG-1002', title: 'Documentation: update QoS setup guide for R7800',             status: 'closed',     priority: 'low',      created: 3,  component: 'Docs',     type: 'Task'    },
  { id: 'NTG-0998', title: 'LTE modem failover does not restore primary WAN on reboot',   status: 'critical',   priority: 'critical', created: 2,  component: 'Firmware', type: 'Bug'     },
  { id: 'NTG-0995', title: 'Add IPv6 prefix delegation for Orbi Pro WiFi 6 E',            status: 'open',       priority: 'medium',   created: 1,  component: 'WiFi',     type: 'Feature' },
];

function mockJiraDetail(m, idx) {
  return {
    id: 1000 + idx,
    ticket_key: m.id,
    summary: m.title,
    description: 'Offline sample description. Connect Supabase for real Jira fields.',
    issue_type: m.type,
    priority: m.priority,
    status: m.status,
    labels: ['sample'],
    components: m.component ? [m.component] : [],
    reporter: 'reporter@netgear.com',
    assignee: 'assignee@netgear.com',
    created_at: new Date(Date.now() - m.created * 86400000).toISOString(),
    updated_at: new Date().toISOString(),
    project: 'NTG',
  };
}

/** Same list shape as before, with `detail` for the Jira detail panel. */
export const mockTickets = MOCK_JIRA_ROWS.map((m, i) => ({ ...m, detail: mockJiraDetail(m, i) }));

export const barData = [
  { name: 'Firmware', Bug: 12, Feature: 3, Task: 2 },
  { name: 'WiFi',     Bug: 18, Feature: 7, Task: 1 },
  { name: 'Backend',  Bug: 9,  Feature: 2, Task: 4 },
  { name: 'Mobile',   Bug: 14, Feature: 5, Task: 3 },
  { name: 'NAS',      Bug: 6,  Feature: 1, Task: 2 },
  { name: 'Switch',   Bug: 8,  Feature: 4, Task: 1 },
  { name: 'Docs',     Bug: 2,  Feature: 0, Task: 6 },
];

export const sentimentData = [
  { week: 'W1', Good: 34, Neutral: 20, Bad: 12 },
  { week: 'W2', Good: 28, Neutral: 25, Bad: 18 },
  { week: 'W3', Good: 40, Neutral: 18, Bad: 9  },
  { week: 'W4', Good: 22, Neutral: 30, Bad: 22 },
  { week: 'W5', Good: 35, Neutral: 22, Bad: 14 },
  { week: 'W6', Good: 45, Neutral: 17, Bad: 8  },
];

export const keywordData = [
  { name: 'Firmware',  value: 28, color: '#4a6f8f' },
  { name: 'WiFi Drop', value: 22, color: '#5aa3f5' },
  { name: 'Crash',     value: 18, color: '#f5a623' },
  { name: 'Timeout',   value: 14, color: '#7ed44e' },
  { name: 'NAS',       value: 10, color: '#a78bfa' },
  { name: 'Auth',      value: 8,  color: '#34d399' },
];

export const CHART_COLORS = { Bug: '#4a6f8f', Feature: '#5aa3f5', Task: '#f5a623' };
export const SENTIMENT_COLORS = { Good: '#7ed44e', Neutral: '#f5a623', Bad: '#a08070' };

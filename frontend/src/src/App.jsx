import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowDown, ArrowLeft, ArrowRight, ArrowUpRight, BookOpen, Bookmark,
  CalendarDays, Camera, Check, CheckCircle2, ChevronDown, ChevronRight,
  CircleHelp, Clock3, Droplets, ExternalLink, Flower2, Heart, ImagePlus,
  Leaf, Lightbulb, Menu, MessageCircle, Microscope, Plus, Search, Send,
  ShieldCheck, Sparkles, Sprout, Sun, Upload, X, Zap, AlertCircle,
  Activity, Wind, Bug, ThermometerSun, RefreshCw, Home, ScanLine,
  NotebookPen, Stethoscope, ClipboardList
} from 'lucide-react';
import './index.css';
import './polish.css';
import './polish2.css';
import './polish3.css';

const POINTS = {
  WATERING: ['Push a finger 2–3 cm into the soil: dry means water, damp means wait.','Lift the pot: a light pot usually needs a drink.','Water thoroughly until it drains, then empty the saucer.'],
  LIGHT: ['Bright indirect light means a bright room, not direct sun on the leaves.','Your shadow should look soft-edged, not sharp.','Rotate the pot a quarter turn weekly for even growth.'],
  TROUBLESHOOTING: ['Yellow lower leaves often point to too much water.','Yellowing new leaves can mean low nutrients or light.','Change one thing at a time and wait a week.'],
  PESTS: ['Check leaf undersides and stem joints with a torch.','Sticky residue or fine webbing are early warning signs.','Isolate affected plants before treating.'],
  REPOTTING: ['Roots circling the drain holes mean it is time.','Go up only one pot size.','Repot in spring or early summer when growth is active.'],
  SEASONAL: ['Hot weather dries soil faster, so check more often.','Move plants away from hot glass and AC drafts.','Water early morning to reduce stress.'],
};
const WELCOME = [{ role: 'assistant', content: "Hey, plant person! 🌱 I'm Plant Buddy. Ask me about your plants, symptoms, watering, light or anything growing in your little corner of the world." }];
function loadChat() {
  try {
    const v = JSON.parse(localStorage.getItem('leaflens-chat-v1'));
    const ok = Array.isArray(v) && v.length > 0 && v.every(m => m && (m.role === 'user' || m.role === 'assistant') && typeof m.content === 'string');
    return ok ? v : WELCOME;
  } catch { return WELCOME; }
}

class ErrorBoundary extends React.Component {
  state = { error: null };
  static getDerivedStateFromError(error) { return { error }; }
  render() {
    if (!this.state.error) return this.props.children;
    return <div className="page-view" style={{ padding: '60px 24px', maxWidth: 560, margin: '0 auto', textAlign: 'center' }}>
      <h2>Something went sideways.</h2>
      <p style={{ color: '#788174' }}>{String(this.state.error.message || this.state.error)}</p>
      <button className="btn-primary" onClick={() => { try { localStorage.removeItem('leaflens-chat-v1'); } catch {} this.setState({ error: null }); }}>Reset and try again</button>
    </div>;
  }
}
function WeatherCard() {
  const [w, setW] = useState(null);
  useEffect(() => {
    let dead = false;
    const load = (lat, lon, place) => fetch(`https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&current=temperature_2m,relative_humidity_2m,precipitation&daily=uv_index_max&timezone=auto`)
      .then(r => r.json()).then(d => { if (!dead) setW({ t: Math.round(d.current.temperature_2m), h: d.current.relative_humidity_2m, rain: d.current.precipitation, uv: Math.round(d.daily?.uv_index_max?.[0] ?? 0), place }); }).catch(() => {});
    if (navigator.geolocation) navigator.geolocation.getCurrentPosition(p => load(p.coords.latitude, p.coords.longitude, 'Your location'), () => load(28.67, 77.22, 'Delhi'), { timeout: 4000 });
    else load(28.67, 77.22, 'Delhi');
    return () => { dead = true; };
  }, []);
  if (!w) return null;
  const tip = w.rain > 0.2 ? 'It is raining. Skip watering outdoor plants and make sure pots can drain.'
    : w.t >= 35 ? 'Very hot. Water early morning or evening, and move pots away from hot glass and direct sun.'
    : w.t >= 28 ? 'Warm day. Soil will dry faster, so check the top 2 cm before watering.'
    : w.t <= 12 ? 'Cold snap. Water less and keep plants away from drafty windows.'
    : w.h < 30 ? 'Dry air today. Group plants together or mist tropical ones lightly.'
    : 'Comfortable conditions. Stick to your normal watering routine.';
  return <div className="weather-card"><div><small>{w.place.toUpperCase()} · RIGHT NOW</small><div className="temp">{w.t}°</div></div><div><p><b>Today's plant advice:</b> {tip}</p><div className="chips"><span>💧 {w.h}% humidity</span><span>☀️ UV {w.uv}</span>{w.rain > 0 && <span>🌧 {w.rain} mm rain</span>}</div></div></div>;
}
const LEAVES = [
  { x: '-3%', y: '8%', w: 190, d: 46, rot: '-28deg', c: 0, dl: '0s' }, { x: '90%', y: '4%', w: 150, d: 30, rot: '32deg', c: 1, dl: '-2s' },
  { x: '94%', y: '48%', w: 230, d: 62, rot: '-18deg', c: 0, dl: '-4s' }, { x: '-5%', y: '58%', w: 210, d: 54, rot: '40deg', c: 2, dl: '-1s' },
  { x: '78%', y: '82%', w: 130, d: 24, rot: '12deg', c: 1, dl: '-3s' }, { x: '8%', y: '88%', w: 120, d: 20, rot: '-40deg', c: 0, dl: '-5s' },
];
const LEAF_FILL = [['#6f8f45', '#35542a'], ['#f1b84b', '#d9822b'], ['#e0683c', '#a63f1f']];
function FX({ onNavigate, onAddPlant }) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState('');
  const [sel, setSel] = useState(0);
  const [dark, setDark] = useState(() => { try { return localStorage.getItem('leaflens-theme') === 'dark'; } catch { return false; } });
  useEffect(() => { document.documentElement.dataset.theme = dark ? 'dark' : 'light'; try { localStorage.setItem('leaflens-theme', dark ? 'dark' : 'light'); } catch {} }, [dark]);
  const commands = [
    { e: '📸', t: 'Check a plant', k: 'Photo diagnosis', run: () => onNavigate('scan') },
    { e: '🏠', t: 'Go to Overview', k: 'Home', run: () => onNavigate('home') },
    { e: '🌱', t: 'Go to My plants', k: 'Garden', run: () => onNavigate('garden') },
    { e: '➕', t: 'Add a new plant', k: 'Quick add', run: () => onAddPlant() },
    { e: '📚', t: 'Browse care library', k: 'Guides', run: () => onNavigate('library') },
    { e: '💬', t: 'Talk to Plant Buddy', k: 'Chat', run: () => onNavigate('buddy') },
    { e: dark ? '☀️' : '🌙', t: dark ? 'Switch to light mode' : 'Switch to dark mode', k: 'Theme', run: () => setDark(d => !d) },
  ];
  const list = commands.filter(c => (c.t + c.k).toLowerCase().includes(q.toLowerCase()));
  const exec = c => { if (!c) return; setOpen(false); setQ(''); c.run(); };
  useEffect(() => {
    const key = e => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setOpen(o => !o); setQ(''); setSel(0); }
      else if (e.key === 'Escape') setOpen(false);
    };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  }, []);
  useEffect(() => {
    const root = document.documentElement;
    const T = '.home-plant-card,.collection-card,.resource-card,.gallery-card,.shortcut-card,.report-info-card,.stat-tile';
    const B = '.btn-primary,.btn-cream,.header-cta';
    const reset = el => { el.style.removeProperty('--rx'); el.style.removeProperty('--ry'); el.style.removeProperty('--bx'); el.style.removeProperty('--by'); el.classList.remove('tilting'); };
    const move = e => {
      root.style.setProperty('--mx', e.clientX + 'px'); root.style.setProperty('--my', e.clientY + 'px');
      root.style.setProperty('--px', ((e.clientX / innerWidth - .5) * 2).toFixed(3)); root.style.setProperty('--py', ((e.clientY / innerHeight - .5) * 2).toFixed(3));
      const c = e.target.closest?.(T);
      if (c) { const r = c.getBoundingClientRect(); c.style.setProperty('--rx', ((.5 - (e.clientY - r.top) / r.height) * 12).toFixed(2)); c.style.setProperty('--ry', (((e.clientX - r.left) / r.width - .5) * 14).toFixed(2)); c.classList.add('tilting'); }
      const b = e.target.closest?.(B);
      if (b) { const r = b.getBoundingClientRect(); b.style.setProperty('--bx', ((e.clientX - r.left - r.width / 2) * .22).toFixed(1) + 'px'); b.style.setProperty('--by', ((e.clientY - r.top - r.height / 2) * .3).toFixed(1) + 'px'); }
    };
    const out = e => { const el = e.target.closest?.(T + ',' + B); if (el && !el.contains(e.relatedTarget)) reset(el); };
    const click = e => {
      const b = e.target.closest?.(B); if (!b) return;
      const r = b.getBoundingClientRect(), d = Math.max(r.width, r.height), s = document.createElement('span');
      s.className = 'ripple'; s.style.cssText = `width:${d}px;height:${d}px;left:${e.clientX - r.left - d / 2}px;top:${e.clientY - r.top - d / 2}px`;
      b.appendChild(s); setTimeout(() => s.remove(), 700);
    };
    const scroll = () => { const m = document.documentElement.scrollHeight - innerHeight; root.style.setProperty('--sp', m > 0 ? (scrollY / m).toFixed(4) : 0); root.style.setProperty('--sy', (scrollY / 300).toFixed(3)); };
    document.addEventListener('pointermove', move, { passive: true }); document.addEventListener('pointerout', out); document.addEventListener('click', click); addEventListener('scroll', scroll, { passive: true }); scroll();
    return () => { document.removeEventListener('pointermove', move); document.removeEventListener('pointerout', out); document.removeEventListener('click', click); removeEventListener('scroll', scroll); };
  }, []);
  return <>
    <div className="scroll-bar" /><div className="cursor-glow" aria-hidden="true" />
    <div className="leaf-layer" aria-hidden="true">{LEAVES.map((l, i) => <div key={i} className="leaf" style={{ left: l.x, top: l.y, width: l.w, height: l.w * 1.2, '--d': l.d, '--rot': l.rot, '--dl': l.dl }}>
      <svg viewBox="0 0 100 120"><defs><linearGradient id={`lg${i}`} x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor={LEAF_FILL[l.c][0]} /><stop offset="1" stopColor={LEAF_FILL[l.c][1]} /></linearGradient></defs>
        <path d="M50 3C84 24 92 64 50 117C8 64 16 24 50 3Z" fill={`url(#lg${i})`} opacity=".55" /><path d="M50 12V108M50 40L32 30M50 62L28 50M50 40L68 30M50 62L72 50" stroke="#fff" strokeOpacity=".35" strokeWidth="1.6" fill="none" strokeLinecap="round" /></svg></div>)}</div>
    <div className="dock"><button onClick={() => { setOpen(true); setQ(''); setSel(0); }} aria-label="Open command menu">🔎 <span className="hint">Quick actions <kbd>Ctrl K</kbd></span></button><button onClick={() => setDark(d => !d)} aria-label="Toggle dark mode">{dark ? '☀️' : '🌙'}</button></div>
    {open && <div className="cmdk-backdrop" onMouseDown={e => e.target === e.currentTarget && setOpen(false)}><div className="cmdk" role="dialog" aria-label="Quick actions">
      <input autoFocus value={q} placeholder="What do you want to do?" onChange={e => { setQ(e.target.value); setSel(0); }} onKeyDown={e => { if (e.key === 'ArrowDown') { e.preventDefault(); setSel(i => Math.min(i + 1, list.length - 1)); } if (e.key === 'ArrowUp') { e.preventDefault(); setSel(i => Math.max(i - 1, 0)); } if (e.key === 'Enter') exec(list[sel]); }} />
      <ul>{list.map((c, i) => <li key={c.t} className={i === sel ? 'sel' : ''} onMouseEnter={() => setSel(i)} onClick={() => exec(c)}><span>{c.e}</span>{c.t}<small>{c.k}</small></li>)}{!list.length && <li>No matches</li>}</ul>
      <footer><span><kbd>↑</kbd> <kbd>↓</kbd> move</span><span><kbd>Enter</kbd> select</span><span><kbd>Esc</kbd> close</span></footer></div></div>}
  </>;
}
function scoreFrom(r = {}) {
  const t = `${r.likely_issue || ''} ${r.report_summary || ''}`;
  const healthy = /\b(healthy|no (visible|clear|obvious) (disease|issue|problem|sign))/i.test(t) && !/unhealthy|not healthy/i.test(t);
  let n = healthy ? 92 : 62;
  if (/severe|serious|advanced|rot|blight|wilt|infest/i.test(t)) n -= 15;
  if (/mild|early|minor|slight/i.test(t)) n += 8;
  return Math.max(15, Math.min(98, n));
}
const scoreColor = n => n >= 80 ? '#5f7a3a' : n >= 55 ? '#e0a02f' : '#d4552d';
function ScoreRing({ score, issue }) {
  const C = 2 * Math.PI * 46;
  return <div className="score-card"><div className="score-ring"><svg width="112" height="112" viewBox="0 0 112 112"><circle className="bg" cx="56" cy="56" r="46" /><circle className="fg" cx="56" cy="56" r="46" stroke={scoreColor(score)} strokeDasharray={C} strokeDashoffset={C * (1 - score / 100)} style={{ '--c': C }} /></svg><b>{score}</b></div>
    <div><small>ESTIMATED HEALTH SCORE</small><h3>{score >= 80 ? 'Looking good' : score >= 55 ? 'Needs some care' : 'Needs attention soon'}</h3><p>{issue || 'Based on the visible signs in your photo.'}</p></div></div>;
}
function ScanHistory({ history, onNavigate, onClear }) {
  const pts = history.slice(0, 8).reverse();
  return <div className="history"><div className="history-head"><div><span className="eyebrow">YOUR PLANT CHECKS</span><h3>Scan history</h3></div>{history.length > 0 && <button onClick={onClear}>Clear</button>}</div>
    {history.length === 0 ? <div className="history-empty"><span>No checks yet. Snap a photo and your results will be saved here.</span><button className="btn-primary" onClick={() => onNavigate('scan')}>Check a plant</button></div> : <>
      {pts.length > 1 && <svg className="trend" viewBox="0 0 100 40" preserveAspectRatio="none"><polyline fill="none" stroke="#e0683c" strokeWidth="2" strokeLinejoin="round" vectorEffect="non-scaling-stroke" points={pts.map((h, i) => `${i / (pts.length - 1) * 100},${40 - h.score * .38}`).join(' ')} /></svg>}
      <div className="history-row">{history.map(h => <div className="history-item" key={h.id}><span className="pill" style={{ background: scoreColor(h.score) }}>{h.score} / 100</span><b>{h.issue || 'Plant check'}</b><small>{new Date(h.ts).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })} · {new Date(h.ts).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })}</small></div>)}</div></>}
  </div>;
}
const greeting = () => { const h = new Date().getHours(); return h < 12 ? 'Good morning,' : h < 18 ? 'Good afternoon,' : 'Good evening,'; };

function useReveal(dep) {
  useEffect(() => {
    const els = document.querySelectorAll('.gallery-card,.experience-panel,.statement-strip,.bottom-callout,.landing-resource,.shortcut-card,.home-plant-card,.collection-card,.resource-card,.section-heading-row');
    const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } }), { threshold: 0.12 });
    els.forEach(el => { el.classList.add('reveal'); io.observe(el); });
    return () => io.disconnect();
  }, [dep]);
}

function AddPlantDialog({ onSave, onClose }) {
  const [name, setName] = useState('');
  const [room, setRoom] = useState('Living room');
  return <div className="modal-backdrop" role="presentation" onMouseDown={e => e.target === e.currentTarget && onClose()}>
    <form className="plant-dialog" role="dialog" aria-modal="true" aria-label="Add a plant" onSubmit={e => { e.preventDefault(); if (name.trim()) onSave(name.trim(), room); }}>
      <h2>Welcome a new plant</h2><p>Give it a name and a spot. You can refine the care details later.</p>
      <label>PLANT NAME<input autoFocus value={name} onChange={e => setName(e.target.value)} placeholder="e.g. Snake plant" /></label>
      <label>WHERE DOES IT LIVE?<select value={room} onChange={e => setRoom(e.target.value)}>{['Living room','Bedroom','Kitchen','Balcony','Office','Bathroom'].map(r => <option key={r}>{r}</option>)}</select></label>
      <div className="dialog-row"><button type="button" className="ghost" onClick={onClose}>Cancel</button><button className="btn-primary" disabled={!name.trim()}>Add plant <Plus size={16} /></button></div>
    </form></div>;
}

const IMAGES = {
  hero: 'https://images.unsplash.com/photo-1497250681960-ef046c08a56e?auto=format&fit=crop&w=2000&q=90',
  monstera: 'https://images.unsplash.com/photo-1501004318641-b39e6451bec6?auto=format&fit=crop&w=1100&q=88',
  fern: 'https://images.unsplash.com/photo-1518531933037-91b2f5f229cc?auto=format&fit=crop&w=1100&q=88',
  fiddle: 'https://images.unsplash.com/photo-1509423350716-97f9360b4e09?auto=format&fit=crop&w=1100&q=88',
  leaves: 'https://images.unsplash.com/photo-1485955900006-10f4d324d411?auto=format&fit=crop&w=1100&q=88',
  palm: 'https://images.unsplash.com/photo-1494438639946-1ebd1d20bf85?auto=format&fit=crop&w=1100&q=88',
  pot: 'https://images.unsplash.com/photo-1487530811176-3780de880c2d?auto=format&fit=crop&w=1100&q=88',
  greenhouse: 'https://images.unsplash.com/photo-1466692476868-aef1dfb1e735?auto=format&fit=crop&w=1500&q=88',
  close: 'https://images.unsplash.com/photo-1509423350716-97f9360b4e09?auto=format&fit=crop&w=1500&q=88',
};

const ARTICLES = [
  { id: 1, category: 'The basics', title: 'How to actually know when your plant needs water', desc: 'Skip the rigid calendar. Learn to read soil, weight and leaves instead.', time: '5 min read', image: IMAGES.monstera, tag: 'WATERING', icon: Droplets },
  { id: 2, category: 'Light & location', title: 'Bright indirect light, explained like a human', desc: 'Find the sweet spot between a dark corner and a scorched leaf.', time: '4 min read', image: IMAGES.fern, tag: 'LIGHT', icon: Sun },
  { id: 3, category: 'Plant problems', title: 'Yellow leaves: what are they trying to tell you?', desc: 'A practical way to narrow down overwatering, stress and nutrition issues.', time: '7 min read', image: IMAGES.leaves, tag: 'TROUBLESHOOTING', icon: Activity },
  { id: 4, category: 'Plant problems', title: 'A beginner-friendly guide to checking for pests', desc: 'Where to look, what to look for and what to do before reaching for a spray.', time: '6 min read', image: IMAGES.close, tag: 'PESTS', icon: Bug },
  { id: 5, category: 'The basics', title: 'Repotting without the drama', desc: 'Know when to size up, choose a pot and help roots settle in.', time: '6 min read', image: IMAGES.pot, tag: 'REPOTTING', icon: Flower2 },
  { id: 6, category: 'Seasonal care', title: 'A gentler plant-care routine for hot weather', desc: 'Small changes to watering, light and airflow when temperatures rise.', time: '5 min read', image: IMAGES.greenhouse, tag: 'SEASONAL', icon: ThermometerSun },
];

const INITIAL_PLANTS = [
  { id: 'monstera', name: 'Monstera deliciosa', room: 'Living room', water: 'In 2 days', image: IMAGES.monstera, note: 'Bright, indirect light', watered: false },
  { id: 'fern', name: 'Boston fern', room: 'Bedroom', water: 'Check today', image: IMAGES.fern, note: 'Enjoys even moisture', watered: false },
  { id: 'fiddle', name: 'Fiddle-leaf fig', room: 'Reading corner', water: 'In 4 days', image: IMAGES.fiddle, note: 'Keep the light consistent', watered: false },
];

const NAV = [
  { id: 'home', label: 'Overview', icon: Home },
  { id: 'scan', label: 'Plant check', icon: ScanLine },
  { id: 'garden', label: 'My plants', icon: Sprout },
  { id: 'library', label: 'Care library', icon: BookOpen },
  { id: 'buddy', label: 'Plant Buddy', icon: MessageCircle },
];

const toTitle = (value = '') => String(value).replaceAll('_', ' ').replace(/\b\w/g, c => c.toUpperCase());

function readSavedPlants() {
  try {
    const saved = localStorage.getItem('leaflens-plants-v1');
    return saved ? JSON.parse(saved) : INITIAL_PLANTS;
  } catch {
    return INITIAL_PLANTS;
  }
}

export default function App() {
  const [view, setView] = useState('landing');
  const [page, setPage] = useState('home');
  const [latestAnalysis, setLatestAnalysis] = useState(null);
  const [history, setHistory] = useState(() => { try { const v = JSON.parse(localStorage.getItem('leaflens-scans-v1')); return Array.isArray(v) ? v : []; } catch { return []; } });
  useEffect(() => { try { localStorage.setItem('leaflens-scans-v1', JSON.stringify(history.slice(0, 30))); } catch {} }, [history]);
  function recordScan(a) {
    setLatestAnalysis(a);
    const r = a?.combined_report; if (!r) return;
    setHistory(h => [{ id: Date.now(), ts: Date.now(), issue: r.likely_issue || '', score: scoreFrom(r) }, ...h]);
  }
  const [plants, setPlants] = useState(readSavedPlants);
  const [selectedArticle, setSelectedArticle] = useState(null);
  const [notice, setNotice] = useState('');
  const [mobileNav, setMobileNav] = useState(false);
  const [adding, setAdding] = useState(false);
  useReveal(`${view}-${page}-${plants.length}`);

  useEffect(() => {
    const onKey = e => { if (e.key === 'Escape') { setSelectedArticle(null); setAdding(false); setMobileNav(false); } };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);
  useEffect(() => { document.body.style.overflow = (selectedArticle || adding) ? 'hidden' : ''; }, [selectedArticle, adding]);
  useEffect(() => { if (!notice) return; const t = setTimeout(() => setNotice(''), 4000); return () => clearTimeout(t); }, [notice]);

  useEffect(() => {
    localStorage.setItem('leaflens-plants-v1', JSON.stringify(plants));
  }, [plants]);

  function enterApp(target = 'home') {
    setPage(target);
    setView('app');
    setNotice('');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function navigate(target) {
    setPage(target);
    setMobileNav(false);
    setSelectedArticle(null);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function addPlant() { setAdding(true); }

  function savePlant(name, room) {
    setAdding(false);
    const newPlant = {
      id: `plant-${Date.now()}`,
      name,
      room,
      water: 'Set a routine',
      image: IMAGES.pot,
      note: 'Add a care note when you learn more',
      watered: false,
    };
    setPlants(prev => [newPlant, ...prev]);
    setNotice(`${name} has been added to your garden on this device.`);
  }

  function toggleWater(id) {
    setPlants(prev => prev.map(p => p.id === id ? { ...p, watered: !p.watered } : p));
  }

  return (
    <div className="app-root">
      {view === 'landing' ? (
        <Landing onEnter={() => enterApp('home')} onScan={() => enterApp('scan')} onResources={() => enterApp('library')} />
      ) : (
        <div className="workspace">
          <header className="workspace-header">
            <button className="brand-lockup" onClick={() => setView('landing')} aria-label="LeafLensAI home">
              <span className="brand-symbol"><Sprout size={23} /></span>
              <span className="brand-type">leaflens<span>ai</span></span>
            </button>
            <nav className="desktop-nav" aria-label="Main navigation">
              {NAV.map(item => {
                const Icon = item.icon;
                return <button key={item.id} className={page === item.id ? 'active' : ''} onClick={() => navigate(item.id)}><Icon size={17} />{item.label}</button>;
              })}
            </nav>
            <div className="header-actions">
              <span className="status-chip"><i /> YOUR GARDEN IS READY</span>
              <div className="profile-orb">🌱</div>
            </div>
            <button className="mobile-menu-button" onClick={() => setMobileNav(v => !v)} aria-label="Toggle navigation">{mobileNav ? <X /> : <Menu />}</button>
          </header>
          {mobileNav && <div className="mobile-nav-panel">{NAV.map(item => { const Icon = item.icon; return <button key={item.id} className={page === item.id ? 'active' : ''} onClick={() => navigate(item.id)}><Icon size={19}/>{item.label}</button>; })}</div>}

          <main className="workspace-main">
            {notice && <div className="global-notice"><CheckCircle2 size={18}/>{notice}<button onClick={() => setNotice('')}><X size={17}/></button></div>}
            {page === 'home' && <Overview history={history} onClearHistory={() => setHistory([])} plants={plants} onNavigate={navigate} onAddPlant={addPlant} />}
            {page === 'scan' && <PlantCheck onAskBuddy={() => navigate('buddy')} analysis={latestAnalysis} setAnalysis={recordScan} />}
            {page === 'garden' && <MyGarden plants={plants} onAddPlant={addPlant} onWater={toggleWater} onScan={() => navigate('scan')} />}
            {page === 'library' && <CareLibrary onArticle={setSelectedArticle} />}
            {page === 'buddy' && <ErrorBoundary key="buddy"><PlantBuddy analysis={latestAnalysis} /></ErrorBoundary>}
          </main>
          <footer className="workspace-footer"><span>LEAFLENSAI <i>✳</i> GROW GOOD THINGS.</span><span>PLANT CARE, WITH A CLOSER LOOK.</span><span>© 2026</span></footer>
          <MobileTabBar page={page} onNavigate={navigate} />
        </div>
      )}
      <FX onNavigate={navigate} onAddPlant={addPlant} />
      {adding && <AddPlantDialog onSave={savePlant} onClose={() => setAdding(false)} />}
      {selectedArticle && <ArticleModal article={selectedArticle} onClose={() => setSelectedArticle(null)} />}
    </div>
  );
}

function Landing({ onEnter, onScan, onResources }) {
  const scrollTo = id => document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' });
  return (
    <div className="landing-shell">
      <div className="outer-meta"><span><Bookmark size={17} fill="currentColor" /> A LITTLE SPACE TO GROW</span><span>MADE FOR THE PLANT-CURIOUS <Heart size={16} fill="currentColor" /></span></div>
      <section className="landing-hero">
        <div className="hero-image" style={{ backgroundImage: `url(${IMAGES.hero})` }} />
        <div className="hero-wash" />
        <header className="landing-header">
          <button className="landing-logo" onClick={onEnter}><span><Sprout size={24}/></span> LEAFLENS<span className="logo-ai">AI.</span></button>
          <nav><button onClick={() => scrollTo('story')}>The idea</button><button onClick={() => scrollTo('features')}>Explore</button><button onClick={onResources}>Care library</button></nav>
          <button className="header-cta" onClick={onEnter}>Open your garden <ArrowUpRight size={16}/></button>
        </header>
        <div className="hero-copy">
          <span className="eyebrow"><Sparkles size={15}/> A FRESH TAKE ON PLANT CARE</span>
          <h1>PLANT CARE<br /><span>SHOULDN'T BE</span><br />A GUESS.</h1>
          <p>Get to know your plants a little better. Spot the signs, understand what they might mean, and find your next best step.</p>
          <div className="hero-actions"><button className="btn-primary" onClick={onScan}>Check a plant <ArrowUpRight size={17}/></button><button className="btn-quiet" onClick={() => scrollTo('features')}>Take a look around <ArrowDown size={16}/></button></div>
          <div className="hero-proof"><span><CheckCircle2 size={15}/> Clear, practical guidance</span><span><CheckCircle2 size={15}/> Made for curious growers</span></div>
        </div>
        <div className="hero-phone-wrap" aria-label="LeafLensAI app preview">
          <PhonePreview />
          <div className="floating-note note-left"><span><ScanLine size={17}/></span><b>Plant check</b><small>Look a little closer</small></div>
          <div className="floating-note note-right"><span className="coral-circle"><Sparkles size={16}/></span><b>Care, made clearer</b><small>Your next step, explained</small></div>
        </div>
        <div className="hero-bottomline"><span>01 / A MORE THOUGHTFUL WAY TO GROW</span><span>SCROLL TO FIND YOUR GREEN THUMB <ArrowDown size={14}/></span></div>
      </section>

      <section className="statement-strip" id="story"><span className="statement-star">✳</span><p>Less guessing. More growing. <em>A little more confidence with every leaf.</em></p><span className="statement-code">LEAFLENSAI / 001</span></section>

      <section className="feature-gallery" id="features">
        <div className="gallery-intro"><div><span className="eyebrow eyebrow-light">A PLANT COMPANION, NOT JUST ANOTHER APP</span><h2>REIMAGINED<br />AS A <em>LIVING GALLERY.</em></h2></div><p>From a curious first scan to the everyday rituals that help your plants thrive, every part of your growing life gets a little more thoughtful.</p></div>
        <div className="gallery-grid">
          <article className="gallery-card gallery-scan" style={{ backgroundImage: `url(${IMAGES.monstera})` }}><div className="gallery-overlay"/><span className="gallery-number">01 / NOTICE</span><div className="gallery-card-copy"><h3>Every leaf<br />has a story.</h3><p>Look closer at visible signs and explore what they could mean.</p><button onClick={onScan}>Try a plant check <ArrowUpRight size={16}/></button></div><div className="gallery-stamp"><ScanLine size={26}/></div></article>
          <article className="gallery-card gallery-rhythm" style={{ backgroundImage: `url(${IMAGES.fern})` }}><div className="gallery-overlay"/><span className="gallery-number">02 / CARE</span><div className="gallery-card-copy"><h3>Every plant<br />has a rhythm.</h3><p>Build gentler routines for water, light and everyday care.</p><button onClick={onEnter}>Explore your garden <ArrowUpRight size={16}/></button></div><div className="floating-care"><Droplets size={17}/><span>CARE ROUTINE</span><b>One day at a time</b></div></article>
          <article className="gallery-card gallery-buddy"><div className="buddy-spark">✳</div><span className="gallery-number">03 / LEARN</span><h3>Curiosity<br />looks good<br /><em>on you.</em></h3><p>Ask questions, learn the why, and make more confident plant-care decisions.</p><button onClick={onEnter}>Meet your plant buddy <ArrowUpRight size={16}/></button><div className="chat-quote">“Why are the edges of my leaves turning brown?”</div></article>
        </div>
        <div className="gallery-footer"><span>BUILT FOR THE PLANT-CURIOUS</span><span>THE LEAFLENSAI WAY / 01—03</span></div>
      </section>

      <section className="experience-section">
        <div className="experience-title"><span className="eyebrow"><Leaf size={15}/> YOUR GREEN WORLD, IN YOUR POCKET</span><h2>A LITTLE GARDEN.<br /><em>A LOT OF HEART.</em></h2><p>A calm, useful space for the plants you love and the questions that come with them.</p></div>
        <div className="experience-grid">
          <div className="experience-panel panel-garden"><div className="panel-copy"><span>01 / YOUR SPACE</span><h3>Know your<br /><em>green crew.</em></h3><p>Keep your plants, care notes and little wins together.</p></div><PhoneGarden /></div>
          <div className="experience-panel panel-scan"><div className="panel-copy"><span>02 / A CLOSER LOOK</span><h3>Understand<br /><em>what you see.</em></h3><p>Turn a leaf photo into observations and sensible next steps.</p></div><div className="scan-photo"><img src={IMAGES.leaves} alt="Close-up of leafy foliage"/><div className="scan-frame"><i/><i/><i/><i/></div><div className="scan-glass-card"><span>YOUR PLANT CHECK</span><b>A clearer picture starts here.</b><div className="fake-progress"><i/></div></div></div></div>
        </div>
        <div className="bottom-callout"><div><span className="eyebrow">YOUR PLANT ERA STARTS HERE</span><h3>Ready to grow<br /><em>something good?</em></h3></div><button className="btn-primary" onClick={onEnter}>Enter LeafLensAI <ArrowUpRight size={17}/></button></div>
      </section>
      <section className="landing-resource"><div><span className="eyebrow"><BookOpen size={15}/> THE GROWING GUIDE</span><h2>A little knowledge<br /><em>goes a long way.</em></h2><p>Find approachable guides for watering, light, pests, repotting and those mysterious leaves.</p></div><button className="btn-primary" onClick={onResources}>Explore the care library <ArrowUpRight size={17}/></button><div className="resource-leaves"><Leaf/><Leaf/><Leaf/></div></section>
      <footer className="landing-footer"><button className="landing-logo" onClick={onEnter}><span><Sprout size={22}/></span> LEAFLENS<span className="logo-ai">AI.</span></button><span>GROW GOOD THINGS. TAKE NOTHING FOR GRANTED.</span><span>© LEAFLENSAI 2026</span></footer>
    </div>
  );
}

function PhonePreview() {
  return <div className="mock-phone"><div className="mock-notch"/><div className="mock-status"><span>9:41</span><span>● ▮ ▰</span></div><div className="mock-greeting">YOUR LITTLE GREEN CORNER</div><div className="mock-title">What are we<br/><em>growing today?</em></div><div className="mock-search"><Search size={14}/> Search plants or problems...</div><div className="mock-feature" style={{ backgroundImage: `linear-gradient(90deg,#1e4132d9,#1e413200),url(${IMAGES.monstera})` }}><span>YOUR NEW FAVOURITE TOOL</span><b>Plant check</b><small>Take a closer look</small></div><div className="mock-shortcuts"><span><Droplets/>Water</span><span><Sun/>Light</span><span><ScanLine/>Check</span></div><div className="mock-list-title">YOUR PLANTS <small>See all</small></div><div className="mock-plant"><img src={IMAGES.fern}/><b>Little Fern</b><small>Doing well</small></div><div className="mock-plant"><img src={IMAGES.fiddle}/><b>Fiddle-leaf fig</b><small>Needs a check-in</small></div></div>;
}
function PhoneGarden() {
  return <div className="garden-phone"><div className="mini-notch"/><div className="garden-phone-time">9:41 <span>● ▰</span></div><span className="garden-phone-greet">Hey, green thumb!</span><b className="garden-phone-title">Your garden <em>(03)</em></b>{[[IMAGES.monstera,'Monstera','2 days'],[IMAGES.fern,'Boston fern','Today'],[IMAGES.fiddle,'Fiddle-leaf fig','5 days']].map(([img,name,time])=><div className="phone-plant-row" key={name}><img src={img}/><b>{name}</b><span>{time}</span></div>)}<div className="phone-dock">⌂　◉　♡　◎</div></div>;
}

function WorkspaceTitle({ eyebrow, title, accent, description, action }) {
  return <div className="page-heading"><div><span className="eyebrow"><span className="eyebrow-dash"/>{eyebrow}</span><h1>{title}<br/><em>{accent}</em></h1><p>{description}</p></div>{action}</div>;
}

function Overview({ history = [], onClearHistory, plants, onNavigate, onAddPlant }) {
  const [query, setQuery] = useState('');
  const featured = plants.slice(0, 3);
  return <div className="page-view overview-page">
    <WorkspaceTitle eyebrow="YOUR OWN LITTLE GREENHOUSE" title={greeting()} accent="what are we growing?" description="A little check-in can make a big difference. Find a care guide, scan a leaf or spend a minute with your green crew." action={<div className="today-badge"><Sun size={21}/><span><b>A fresh start</b><small>One plant at a time</small></span></div>}/>
    <div className="overview-hero"><div className="overview-hero-copy"><span className="eyebrow eyebrow-light">YOUR NEW FAVOURITE PLANT TOOL</span><h2>Something on<br/>your plant's <em>mind?</em></h2><p>Share a photo and get a thoughtful plant-health check, with practical next steps you can actually use.</p><button className="btn-cream" onClick={() => onNavigate('scan')}>Check a leaf <ArrowUpRight size={17}/></button></div><div className="overview-hero-image" style={{ backgroundImage: `url(${IMAGES.monstera})` }}><div className="image-label"><ScanLine size={17}/> A CLOSER LOOK</div></div></div>
    <WeatherCard />
    <ScanHistory history={history} onNavigate={onNavigate} onClear={onClearHistory} />
    <div className="stats-row"><div className="stat-tile"><b>{plants.length}</b><span>PLANTS</span></div><div className="stat-tile accent"><b>{plants.filter(p => !p.watered).length}</b><span>TO CHECK TODAY</span></div><div className="stat-tile"><b>{plants.filter(p => p.watered).length}</b><span>WATERED</span></div></div>
    <div className="section-heading-row"><div><span className="eyebrow">MAKE YOURSELF AT HOME</span><h2>Your quick picks.</h2></div><span className="section-aside">USEFUL THINGS, RIGHT THIS WAY</span></div>
    <div className="shortcut-grid"><button className="shortcut-card shortcut-peach" onClick={() => onNavigate('scan')}><span><ScanLine/></span><b>Check a leaf</b><small>Look for visible signs</small><ArrowUpRight className="shortcut-arrow"/></button><button className="shortcut-card shortcut-sage" onClick={() => onNavigate('garden')}><span><Sprout/></span><b>My plants</b><small>Visit your green crew</small><ArrowUpRight className="shortcut-arrow"/></button><button className="shortcut-card shortcut-cream" onClick={() => onNavigate('library')}><span><BookOpen/></span><b>Care library</b><small>Find your plant answers</small><ArrowUpRight className="shortcut-arrow"/></button><button className="shortcut-card shortcut-olive" onClick={() => onNavigate('buddy')}><span><MessageCircle/></span><b>Ask Plant Buddy</b><small>Curiosity welcome</small><ArrowUpRight className="shortcut-arrow"/></button></div>
    <div className="section-heading-row plants-heading"><div><span className="eyebrow">THE PLANTS YOU'RE ROOTING FOR</span><h2>Your green crew.</h2></div><button className="text-action" onClick={() => onNavigate('garden')}>See your garden <ArrowRight size={16}/></button></div>
    <div className="home-plant-grid">{featured.map(plant => <PlantCard key={plant.id} plant={plant} onOpen={() => onNavigate('garden')}/>) }<button className="add-plant-tile" onClick={onAddPlant}><span><Plus size={26}/></span><b>Make room for one more.</b><small>Add a plant to your collection</small></button></div>
    <div className="overview-bottom-grid"><div className="quote-card"><span className="eyebrow">A LITTLE PLANT WISDOM</span><p>“To plant a garden is to believe in tomorrow.”</p><small>— AUDREY HEPBURN</small></div><div className="resource-promo"><div><span className="eyebrow">NEED A QUICK ANSWER?</span><h3>Good care starts<br/>with <em>good questions.</em></h3><button className="text-action" onClick={() => onNavigate('library')}>Visit the growing guide <ArrowRight size={16}/></button></div><div className="resource-icon"><BookOpen size={43}/></div></div></div>
  </div>;
}

function PlantCard({ plant, onOpen }) {
  return <article className="home-plant-card"><button className="plant-image-button" onClick={onOpen}><img src={plant.image} alt={plant.name}/><span className="plant-tag">IN YOUR GARDEN</span><span className="plant-open"><ArrowUpRight size={17}/></span></button><div className="home-plant-info"><div><h3>{plant.name}</h3><p>{plant.room} · {plant.note}</p></div><span className="water-label"><Droplets size={14}/>{plant.water}</span></div></article>;
}

function PlantCheck({ onAskBuddy, analysis, setAnalysis }) {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState('');
  const [plantName, setPlantName] = useState('');
  const [symptoms, setSymptoms] = useState('');
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const input = useRef(null);
  const [stage, setStage] = useState(0);
  useEffect(() => { if (!loading) { setStage(0); return; } const t = setInterval(() => setStage(s => Math.min(s + 1, 3)), 2200); return () => clearInterval(t); }, [loading]);

  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);

  function selectFile(selected) {
    if (!selected) return;
    if (!selected.type.startsWith('image/')) { setError('Please upload a JPG, PNG or WEBP image.'); return; }
    if (selected.size > 12 * 1024 * 1024) { setError('Please choose an image smaller than 12 MB.'); return; }
    setFile(selected);
    setPreview(URL.createObjectURL(selected));
    setAnalysis(null);
    setError('');
  }

  async function runAnalysis() {
    if (!file) { setError('Choose a photo of your plant first.'); return; }
    setLoading(true); setError(''); setAnalysis(null);
    const body = new FormData();
    body.append('file', file);
    body.append('plant_name', plantName);
    body.append('symptoms', symptoms);
    try {
      const response = await fetch('/api/analyze', { method: 'POST', body });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'We could not complete this plant check.');
      setAnalysis(data);
    } catch (err) {
      setError(err.message.includes('Failed to fetch') ? 'Could not reach LeafLensAI. Make sure the FastAPI server is running on port 8000.' : err.message);
    } finally { setLoading(false); }
  }


  return <div className="page-view check-page">
    <WorkspaceTitle eyebrow="THE LEAFLENS PLANT CHECK" title="Every leaf has" accent="a story to tell." description="Share a clear photo and tell us what you've noticed. We'll look at the visible details and help you figure out a sensible next step." action={<div className="scan-step-count"><b>01</b><span>YOUR PLANT CHECK</span></div>}/>
    <div className="check-layout">
      <section className="check-form-card">
        <div className="form-card-heading"><div><span className="eyebrow">FIRST, THE PHOTO</span><h2>Let's meet your leaf.</h2><p>A close, well-lit photo works best.</p></div><div className="camera-bubble"><Camera size={23}/></div></div>
        <input ref={input} className="visually-hidden" type="file" accept="image/*" capture="environment" onChange={e => selectFile(e.target.files?.[0])}/>
        {!preview ? <div className={`drop-area ${dragging ? 'dragging' : ''}`} role="button" tabIndex="0" onClick={() => input.current?.click()} onKeyDown={e => e.key === 'Enter' && input.current?.click()} onDragOver={e => {e.preventDefault();setDragging(true);}} onDragLeave={() => setDragging(false)} onDrop={e => {e.preventDefault();setDragging(false);selectFile(e.dataTransfer.files?.[0]);}}><div className="upload-art"><ImagePlus size={34}/><span>✳</span></div><h3>Drop your photo here.</h3><p>Or choose one from your device.</p><button type="button" className="btn-upload"><Upload size={17}/> Choose a photo</button><small>JPG · PNG · WEBP &nbsp; / &nbsp; UP TO 12 MB</small></div> : <div className={`chosen-image ${loading ? 'scanning' : ''}`}><img src={preview} alt="Selected plant"/><div className="chosen-label"><CheckCircle2 size={16}/> READY FOR A CLOSER LOOK</div><button onClick={() => {setFile(null);setPreview('');setAnalysis(null);if(input.current)input.current.value='';}} aria-label="Remove selected photo"><X size={18}/></button></div>}
        <div className="form-fields"><label>WHAT PLANT IS IT? <span>OPTIONAL</span><input value={plantName} onChange={e => setPlantName(e.target.value)} placeholder="e.g. Tomato, Monstera, Rose..."/></label><label>WHAT HAVE YOU NOTICED? <span>OPTIONAL</span><textarea rows="3" value={symptoms} onChange={e => setSymptoms(e.target.value)} placeholder="Yellow leaves, tiny spots, curling, drooping..."/></label></div>
        {loading && <div className="scan-progress" role="status" aria-live="polite">{['Inspecting your photo','Reading visible signs','Comparing possible causes','Writing your care plan'].map((t,i) => <div key={t} className={i < stage ? 'done' : i === stage ? 'on' : ''}><i/>{t}</div>)}</div>}
        {error && <div className="inline-error" role="alert"><AlertCircle size={18}/>{error}</div>}
        <button className="btn-primary analyze-button" disabled={!file || loading} onClick={runAnalysis}>{loading ? <><RefreshCw className="spin" size={18}/> Taking a closer look...</> : <><Sparkles size={18}/> Check my plant <ArrowUpRight size={18}/></>}</button>
        <p className="privacy-note"><ShieldCheck size={15}/> AI-assisted guidance, not a confirmed diagnosis.</p>
      </section>
      <aside className="check-aside"><div className="aside-visual" style={{ backgroundImage: `linear-gradient(180deg,#19392d05,#19392db8),url(${IMAGES.fern})` }}><span className="aside-floating-pill"><Sparkles size={14}/> A LITTLE MORE CLARITY</span><div><b>Care starts<br/>with noticing.</b><small>Look closely. Learn gently. Grow confidently.</small></div></div><div className="check-tip"><Lightbulb size={22}/><div><b>Photo tip</b><p>Try natural daylight, show the whole affected leaf, and include both sides when possible.</p></div></div><div className="check-steps"><span className="eyebrow">WHAT HAPPENS NEXT</span><div><span>01</span><p><b>We inspect the image</b><small>Visible signs and plant details are examined.</small></p></div><div><span>02</span><p><b>We make sense of the clues</b><small>Possible explanations are compared carefully.</small></p></div><div><span>03</span><p><b>You get practical next steps</b><small>Low-risk care guidance, not guesswork.</small></p></div></div></aside>
    </div>
    {analysis && <PlantReport result={analysis} onAskBuddy={onAskBuddy}/>}
  </div>;
}

function PlantReport({ result, onAskBuddy }) {
  const report = result.combined_report || {};
  const visual = result.gemini_analysis || {};
  const classifier = result.classifier || {};
  const actions = report.recommended_actions || [];
  const visible = visual.visible_symptoms || [];
  const [expanded, setExpanded] = useState(false);
  return <section className="plant-report">
    <div className="report-heading"><div><span className="eyebrow">YOUR PLANT CHECK-IN</span><h2>Here's what we <em>noticed.</em></h2><p>A single, practical summary of the visible clues and what you can do next.</p></div><span className={`report-complete ${result.analysis_complete ? '' : 'is-partial'}`}>{result.analysis_complete ? <CheckCircle2 size={17}/> : <AlertCircle size={17}/>} {result.analysis_complete ? 'CHECK COMPLETE' : 'PARTIAL RESULT'}</span></div>
    {!result.analysis_complete && <div className="inline-error">{result.message || 'The full report was not available. Please try again.'}</div>}
    <ScoreRing score={scoreFrom(report)} issue={report.likely_issue} />
    <div className="report-actions"><button onClick={() => { const t = [report.likely_issue, report.report_summary, ...(report.recommended_actions||[]).map(a => `${a.step||''}. ${a.title}: ${a.details}`)].filter(Boolean).join('\n'); navigator.clipboard?.writeText(t); }}>Copy summary</button><button onClick={() => window.print()}>Print report</button></div>
    <div className="report-hero-card"><div className="report-hero-symbol"><Leaf size={31}/></div><div><span>YOUR LIKELY FINDING</span><h3>{report.likely_issue || toTitle(classifier.prediction?.class || 'Plant assessment')}</h3><p>{report.report_summary || visual.visual_analysis_summary || 'Your image has been assessed.'}</p></div><div className="report-assurance"><ShieldCheck size={19}/><span>Thoughtful<br/>guidance</span></div></div>
    {visible.length > 0 && <div className="report-block"><div className="report-block-heading"><div><span className="eyebrow">WHAT WE CAN SEE</span><h3>Visible details.</h3></div><span className="block-count">{visible.length} OBSERVATIONS</span></div><div className="observation-grid">{visible.map((item,i) => <div key={i}><CheckCircle2 size={18}/><span>{item}</span></div>)}</div></div>}
    {report.supporting_evidence?.length > 0 && <div className="report-block"><div className="report-block-heading"><div><span className="eyebrow">THE REASONING</span><h3>What supports this assessment.</h3></div></div><div className="evidence-list">{report.supporting_evidence.map((item,i)=><p key={i}><span>{String(i+1).padStart(2,'0')}</span>{item}</p>)}</div></div>}
    <div className="care-plan-card"><div className="care-plan-intro"><span className="eyebrow eyebrow-light">YOUR NEXT LITTLE STEPS</span><h3>A care plan that<br/><em>makes sense.</em></h3><p>Start with the simple things. Make changes gradually and watch how your plant responds.</p></div><div className="care-action-list">{actions.length ? actions.map((item,i)=><div className="care-action" key={i}><span className="care-number">{String(item.step || i+1).padStart(2,'0')}</span><div><b>{item.title}</b><p>{item.details}</p><small>{toTitle(item.priority || 'Suggested')} PRIORITY</small></div></div>) : <p>No specific care action was returned. Consider sharing more context or consulting a local plant specialist.</p>}</div></div>
    <div className="report-columns">{report.prevention_tips?.length > 0 && <div className="report-info-card"><span className="eyebrow">KEEP THINGS THRIVING</span><h3>Prevention notes.</h3>{report.prevention_tips.map((item,i)=><p key={i}><Sprout size={17}/>{item}</p>)}</div>}{report.avoid_for_now?.length > 0 && <div className="report-info-card caution-card"><span className="eyebrow">A LITTLE CAUTION</span><h3>What to avoid.</h3>{report.avoid_for_now.map((item,i)=><p key={i}><ShieldCheck size={17}/>{item}</p>)}</div>}</div>
    {report.monitoring_plan?.length > 0 && <div className="monitoring-panel"><CalendarDays size={23}/><div><b>Keep an eye on things.</b>{report.monitoring_plan.map((item,i)=><p key={i}>{item}</p>)}</div></div>}
    <button className="details-toggle" onClick={() => setExpanded(v => !v)}>{expanded ? 'Hide assessment details' : 'View assessment details'}<ChevronDown size={17} className={expanded ? 'rotated' : ''}/></button>
    {expanded && <div className="assessment-details"><p><b>Plant identification:</b> {visual.plant_identification || 'Not available'}</p><p><b>Identification confidence:</b> {toTitle(visual.identification_confidence || 'Unknown')}</p><p><b>Other possibilities:</b> {(visual.alternative_explanations || []).join('; ') || 'Not supplied'}</p><p><b>What is still unknown:</b> {(report.uncertainties || []).join('; ') || 'Not supplied'}</p><p><b>When to seek help:</b> {report.when_to_seek_expert || 'Consult a qualified local plant specialist if symptoms worsen.'}</p><p className="disclaimer"><ShieldCheck size={16}/>{report.medical_or_agricultural_disclaimer || 'AI-assisted guidance, not a confirmed diagnosis.'}</p></div>}
    <div className="report-end"><div><span className="eyebrow">QUESTIONS? WE'RE HERE.</span><h3>Want to understand<br/>a little <em>more?</em></h3></div><button className="btn-primary" onClick={onAskBuddy}>Talk to Plant Buddy <MessageCircle size={17}/></button></div>
  </section>;
}

function MyGarden({ plants, onAddPlant, onWater, onScan }) {
  return <div className="page-view garden-page"><WorkspaceTitle eyebrow="YOUR PERSONAL PLANT COLLECTION" title="Meet your" accent="green crew." description="A little home for the plants you're growing, the care you're learning and the moments worth remembering." action={<button className="btn-primary" onClick={onAddPlant}><Plus size={17}/> Add a plant</button>}/><div className="garden-banner" style={{ backgroundImage: `linear-gradient(90deg,#1f4133d9,#1f413300),url(${IMAGES.greenhouse})` }}><div><span className="eyebrow eyebrow-light">A COLLECTION IN PROGRESS</span><h2>Room to grow.<br/><em>Always.</em></h2><p>Every new leaf is a little win.</p></div><span className="garden-count">{String(plants.length).padStart(2,'0')}<small>PLANTS IN YOUR SPACE</small></span></div><div className="progress-card"><div><span>Today's watering</span><span>{plants.filter(p => p.watered).length} / {plants.length}</span></div><div className="progress-track"><i style={{ width: `${plants.length ? plants.filter(p => p.watered).length / plants.length * 100 : 0}%` }}/></div></div><div className="section-heading-row garden-list-heading"><div><span className="eyebrow">YOUR PLANTS, YOUR PACE</span><h2>The collection.</h2></div><span className="section-aside">A LITTLE LOVE GOES A LONG WAY</span></div><div className="garden-collection">{plants.map(plant => <article className="collection-card" key={plant.id}><div className="collection-image"><img src={plant.image} alt={plant.name}/><button aria-label="Favourite"><Heart size={18}/></button></div><div className="collection-info"><span className="eyebrow">{plant.room}</span><h3>{plant.name}</h3><p>{plant.note}</p><div className="collection-routine"><Droplets size={16}/><span>{plant.water}</span></div><button className={plant.watered ? 'water-done' : 'water-mark'} onClick={() => onWater(plant.id)}>{plant.watered ? <><Check size={16}/> Watered today</> : <><Droplets size={16}/> Mark as watered</>}</button></div></article>)}<button className="collection-add" onClick={onAddPlant}><span><Plus size={30}/></span><h3>Make room<br/>for one more.</h3><p>Your next leafy friend is waiting.</p></button></div><div className="garden-journal-cta"><div><span className="eyebrow">START A LITTLE JOURNAL</span><h3>Notice the changes.<br/><em>Celebrate the growth.</em></h3><p>Take a plant photo now and compare it with a future check-in.</p><button className="btn-primary" onClick={onScan}>Start with a plant check <ArrowUpRight size={17}/></button></div><img src={IMAGES.fern} alt="Fern leaves"/></div></div>;
}

function CareLibrary({ onArticle }) {
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState('Everything');
  const categories = ['Everything','The basics','Light & location','Plant problems','Seasonal care'];
  const filtered = useMemo(() => ARTICLES.filter(a => (category === 'Everything' || a.category === category) && `${a.title} ${a.desc} ${a.category} ${a.tag}`.toLowerCase().includes(query.toLowerCase())), [query, category]);
  return <div className="page-view library-page"><WorkspaceTitle eyebrow="THE LEAFLENSAI GROWING GUIDE" title="A little knowledge" accent="goes a long way." description="Approachable guides for the everyday questions, the mysterious leaves and the little rituals that help plants thrive." action={<div className="library-mark"><BookOpen size={27}/><span>THE<br/>GROWING<br/>GUIDE</span></div>}/><div className="library-hero"><div><span className="eyebrow eyebrow-light">LEARN SOMETHING LEAFY</span><h2>Good care starts<br/>with <em>good questions.</em></h2><p>Small, useful reads for growing with a little more confidence.</p></div><img src={IMAGES.pot} alt="A plant in a pot"/></div><div className="library-toolbar"><div className="library-search"><Search size={19}/><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Search watering, yellow leaves, light..."/><span>{filtered.length} GUIDES</span></div><div className="category-filters">{categories.map(item => <button key={item} className={category === item ? 'selected' : ''} onClick={() => setCategory(item)}>{item}</button>)}</div></div><div className="resource-grid">{filtered.map((article,i) => <ResourceCard key={article.id} article={article} featured={i===0 && category==='Everything' && !query} onClick={() => onArticle(article)}/>)}</div>{filtered.length===0 && <div className="empty-state"><Search size={35}/><h3>No guides found just yet.</h3><p>Try a different search or pick another topic.</p></div>}<div className="library-note"><Lightbulb size={24}/><div><b>A gentle reminder</b><p>Plant care isn't one-size-fits-all. Use these guides as a starting point, then notice what works for your plant and its environment.</p></div></div></div>;
}

function ResourceCard({ article, featured, onClick }) {
  return <button className={`resource-card ${featured ? 'resource-featured' : ''}`} onClick={onClick}><div className="resource-image"><img src={article.image} alt=""/><span>{article.tag}</span><i><ArrowUpRight size={18}/></i></div><div className="resource-copy"><span>{article.category} <b>·</b> {article.time}</span><h3>{article.title}</h3><p>{article.desc}</p><strong>Read the guide <ArrowRight size={15}/></strong></div></button>;
}

function ArticleModal({ article, onClose }) {
  const Icon = article.icon;
  return <div className="modal-backdrop" role="presentation" onMouseDown={e => e.target===e.currentTarget && onClose()}><article className="article-modal"><button className="modal-close" onClick={onClose} aria-label="Close article"><X/></button><img src={article.image} alt=""/><div className="article-content"><span className="eyebrow"><Icon size={15}/>{article.category} · {article.time}</span><h2>{article.title}</h2><p className="article-lede">{article.desc}</p><p>Start by observing the plant rather than following a strict rule. Notice the condition of the leaves, the moisture of the soil, the amount of light the plant receives and whether anything has changed recently.</p><ul className="key-points">{(POINTS[article.tag] || []).map(t => <li key={t}>{t}</li>)}</ul><h3>What to look for</h3><p>Check the plant gently and compare more than one sign. A single yellow leaf, for example, can have several explanations. Look for patterns across the plant and keep notes about when changes appear.</p><h3>A sensible next step</h3><p>Make one small adjustment at a time, then give the plant a little time to respond. Avoid stacking treatments or making several big changes at once. If symptoms spread or become severe, ask a qualified local plant-care professional for help.</p><div className="article-takeaway"><Sparkles size={20}/><p><b>The little takeaway:</b> consistency and observation beat guesswork. Your plant will tell you more when you give it time.</p></div><button className="btn-primary" onClick={onClose}>Back to the care library <ArrowLeft size={17}/></button></div></article></div>;
}

function PlantBuddy({ analysis }) {
  const [messages, setMessages] = useState(loadChat);
  useEffect(() => { try { localStorage.setItem('leaflens-chat-v1', JSON.stringify(messages.slice(-40))); } catch {} }, [messages]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [lang, setLang] = useState('en-IN');
  const [speakOn, setSpeakOn] = useState(false);
  const [listening, setListening] = useState(false);
  const SR = typeof window !== 'undefined' ? (window.SpeechRecognition || window.webkitSpeechRecognition) : null;
  function speak(text) {
    if (!('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text.replace(/[*#_`]/g, ''));
    u.lang = lang; u.rate = 1;
    window.speechSynthesis.speak(u);
  }
  function listen() {
    if (!SR) { setError('Voice input is not supported in this browser. Try Chrome.'); return; }
    const r = new SR(); r.lang = lang; r.interimResults = true;
    r.onstart = () => setListening(true);
    r.onresult = e => setInput(Array.from(e.results).map(x => x[0].transcript).join(' '));
    r.onend = () => setListening(false);
    r.onerror = () => setListening(false);
    r.start();
  }
  useEffect(() => () => { try { window.speechSynthesis?.cancel(); } catch {} }, []);
  const endRef = useRef(null);
  const suggestions = ['Why are my leaves turning yellow?', 'How can I tell if I am overwatering?', 'What should I check for pests?', 'How do I help a new plant settle in?'];
  useEffect(() => endRef.current?.scrollIntoView({ behavior: 'smooth' }), [messages, busy]);

  async function send(text = input) {
    const value = text.trim();
    if (!value || busy) return;
    const next = [...messages, { role: 'user', content: value }];
    setMessages(next); setInput(''); setBusy(true); setError('');
    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: lang === 'hi-IN' ? `${value}\n\n(Please reply in simple Hindi.)` : value, history: next.slice(-10), report: analysis?.combined_report || null }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Plant Buddy is taking a little break.');
      const reply = data.reply || 'I could not prepare a reply just now.';
      setMessages(prev => [...prev, { role: 'assistant', content: reply }]);
      if (speakOn) speak(reply);
    } catch (err) {
      setError(err.message.includes('Failed to fetch') ? 'Could not reach Plant Buddy. Check that the backend is running.' : err.message);
    } finally { setBusy(false); }
  }

  return <div className="page-view buddy-page"><WorkspaceTitle eyebrow="A FRIENDLY VOICE FOR YOUR GREEN CREW" title="Say hello to" accent="Plant Buddy." description="Curious question? Mysterious leaf? Tiny plant emergency? Let's talk it through, one question at a time."/><div className="buddy-layout"><section className="chat-panel"><header className="chat-header"><div className="buddy-avatar"><Sprout size={25}/></div><div><b>Plant Buddy</b><span><i/> HERE WHEN YOUR PLANTS NEED YOU</span></div><span className="chat-powered"><Sparkles size={15}/> YOUR PLANT COMPANION</span></header><div className="chat-context"><span><Leaf size={17}/></span><div><b>Your growing space</b><small>Tell Plant Buddy which plant you're asking about for more useful answers.</small></div></div><div className="chat-tools"><button onClick={() => setLang(l => l === 'en-IN' ? 'hi-IN' : 'en-IN')} title="Switch voice and reply language">🌐 {lang === 'en-IN' ? 'English' : 'हिन्दी'}</button><button className={speakOn ? 'on' : ''} onClick={() => { setSpeakOn(v => !v); window.speechSynthesis?.cancel(); }}>🔊 Read aloud {speakOn ? 'on' : 'off'}</button><button onClick={() => setMessages(WELCOME)}><RefreshCw size={13}/> New chat</button></div><div className="chat-thread" aria-live="polite">{messages.map((m,i)=><div className={`chat-row ${m.role}`} key={i}>{m.role==='assistant' && <span className="chat-avatar"><Sprout size={17}/></span>}<div className="chat-bubble">{m.content}</div></div>)}{busy && <div className="chat-row assistant"><span className="chat-avatar"><Sprout size={17}/></span><div className="chat-bubble typing"><i/><i/><i/></div></div>}<div ref={endRef}/></div>{error && <div className="inline-error chat-error"><AlertCircle size={16}/>{error}</div>}<form className="chat-compose" onSubmit={e => {e.preventDefault();send();}}><input value={input} onChange={e => setInput(e.target.value)} placeholder="Ask anything about your plants..."/><button type="button" className={`mic ${listening ? 'live' : ''}`} onClick={listen} aria-label="Speak your question">🎤</button><button disabled={!input.trim() || busy} aria-label="Send message"><Send size={19}/></button></form><p className="chat-disclaimer"><ShieldCheck size={14}/> Friendly educational guidance, not a confirmed plant diagnosis.</p></section><aside className="buddy-sidebar"><div className="suggestion-card"><span className="eyebrow">NOT SURE WHERE TO START?</span><h3>Try asking...</h3>{suggestions.map((s,i)=><button key={i} onClick={() => send(s)}>{s}<ArrowUpRight size={15}/></button>)}</div><div className="buddy-note"><span>✳</span><h3>Good care starts with noticing.</h3><p>Share what you see, when it started and what changed recently. The little details matter.</p></div><div className="buddy-note buddy-note-cream"><BookOpen size={23}/><h3>Want to learn as you go?</h3><p>Our care library has approachable guides for common plant questions.</p></div></aside></div></div>;
}

function MobileTabBar({ page, onNavigate }) {
  return <nav className="mobile-tabbar">{NAV.map(item => { const Icon=item.icon; return <button key={item.id} className={page===item.id?'active':''} onClick={() => onNavigate(item.id)}><Icon size={20}/><span>{item.label}</span></button>; })}</nav>;
}

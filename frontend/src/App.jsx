import { Geolocation } from '@capacitor/geolocation';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowDown, ArrowLeft, ArrowRight, ArrowUpRight, BookOpen, Bookmark,
  Camera, Check, CheckCircle2, Droplets, Flower2, Heart, ImagePlus,
  Leaf, Lightbulb, Menu, MessageCircle, Plus, Search, Send,
  ShieldCheck, Sparkles, Sprout, Sun, Upload, X, AlertCircle,
  Activity, Bug, ThermometerSun, RefreshCw, Home, ScanLine
} from 'lucide-react';


const API_BASE = import.meta.env.VITE_API_BASE || 'https://leaflensai.onrender.com';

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
      <h2>This view needs a refresh.</h2>
      <p style={{ color: '#788174' }}>Your plant data is safe. Refresh this section and try again.</p>
      <button className="btn-primary" onClick={() => { try { localStorage.removeItem('leaflens-chat-v1'); } catch { /* Optional browser storage or API access may be unavailable. */ } this.setState({ error: null }); }}>Reset and try again</button>
    </div>;
  }
}
function WeatherCard() {
  const [w, setW] = useState(null);
  useEffect(() => {
    let dead = false;
    const load = (lat, lon, place) => fetch(`https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&current=temperature_2m,relative_humidity_2m,precipitation&daily=uv_index_max&timezone=auto`)
      .then(r => r.json()).then(d => { if (!dead) setW({ t: Math.round(d.current.temperature_2m), h: d.current.relative_humidity_2m, rain: d.current.precipitation, uv: Math.round(d.daily?.uv_index_max?.[0] ?? 0), place }); }).catch(() => { /* Weather advice is optional; the rest of the workspace still works. */ });
    const locate = async () => {
      try {
        if (window.Capacitor?.isNativePlatform?.()) {
          await Geolocation.requestPermissions();
          const p = await Geolocation.getCurrentPosition({ timeout: 12000, enableHighAccuracy: false });
          if (!dead) load(p.coords.latitude, p.coords.longitude, 'Your location');
        } else if (navigator.geolocation) {
          navigator.geolocation.getCurrentPosition(
            p => { if (!dead) load(p.coords.latitude, p.coords.longitude, 'Your location'); },
            () => { if (!dead) load(28.67, 77.22, 'Delhi'); },
            { timeout: 10000, enableHighAccuracy: false }
          );
        } else load(28.67, 77.22, 'Delhi');
      } catch {
        if (!dead) load(28.67, 77.22, 'Delhi');
      }
    };
    locate();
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
  useEffect(() => { document.documentElement.dataset.theme = dark ? 'dark' : 'light'; try { localStorage.setItem('leaflens-theme', dark ? 'dark' : 'light'); } catch { /* Optional browser storage or API access may be unavailable. */ } }, [dark]);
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
      if (e.pointerType !== 'mouse') return;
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
function ScanHistory({ history, onNavigate, onClear, onOpen }) {
  const pts = history.slice(0, 8).reverse();
  return <div className="history"><div className="history-head"><div><span className="eyebrow">YOUR PLANT CHECKS</span><h3>Scan history</h3><small className="history-caption">Classifier confidence · not a plant-health score</small></div>{history.length > 0 && <button onClick={onClear}>Clear</button>}</div>
    {history.length === 0 ? <div className="history-empty"><span>No checks yet. Snap a photo and your results will be saved here.</span><button className="btn-primary" onClick={() => onNavigate('scan')}>Check a plant</button></div> : <>
      {pts.length > 1 && <svg className="trend" viewBox="0 0 100 40" preserveAspectRatio="none"><polyline fill="none" stroke="#e0683c" strokeWidth="2" strokeLinejoin="round" vectorEffect="non-scaling-stroke" points={pts.map((h, i) => `${i / (pts.length - 1) * 100},${40 - h.score * .38}`).join(' ')} /></svg>}
      <div className="history-row">{history.map(h => <button className="history-item history-item-button" key={h.id} onClick={() => onOpen?.(h)}><span className="pill" style={{ background: scoreColor(h.score) }}>{h.score}% model score</span><b>{h.issue || 'Plant check'}</b><small>{new Date(h.ts).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })} · {new Date(h.ts).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })}</small><span className="history-open">{h.analysis ? 'Open report ↗' : 'Summary only'}</span></button>)}</div></>}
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

function AddPlantDialog({ initialName = '', onSave, onClose }) {
  const [name, setName] = useState(initialName);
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
  hero: 'https://images.unsplash.com/photo-1497250681960-ef046c08a56e?auto=format&fit=crop&w=1200&q=72',
  monstera: 'https://images.unsplash.com/photo-1501004318641-b39e6451bec6?auto=format&fit=crop&w=800&q=70',
  fern: 'https://images.unsplash.com/photo-1518531933037-91b2f5f229cc?auto=format&fit=crop&w=800&q=70',
  fiddle: 'https://images.unsplash.com/photo-1509423350716-97f9360b4e09?auto=format&fit=crop&w=800&q=70',
  leaves: 'https://images.unsplash.com/photo-1485955900006-10f4d324d411?auto=format&fit=crop&w=800&q=70',
  palm: 'https://images.unsplash.com/photo-1494438639946-1ebd1d20bf85?auto=format&fit=crop&w=800&q=70',
  pot: 'https://images.unsplash.com/photo-1487530811176-3780de880c2d?auto=format&fit=crop&w=800&q=70',
  greenhouse: 'https://images.unsplash.com/photo-1466692476868-aef1dfb1e735?auto=format&fit=crop&w=1000&q=70',
  close: 'https://images.unsplash.com/photo-1509423350716-97f9360b4e09?auto=format&fit=crop&w=1000&q=70',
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
    if (!saved) return INITIAL_PLANTS;
    const today = new Date().toDateString();
    return JSON.parse(saved).map(plant => ({
      ...plant,
      watered: plant.lastWateredAt ? new Date(plant.lastWateredAt).toDateString() === today : false,
    }));
  } catch {
    return INITIAL_PLANTS;
  }
}

export default function App() {
  const [view, setView] = useState('landing');
  const [page, setPage] = useState('home');
  const [latestAnalysis, setLatestAnalysis] = useState(() => { try { return JSON.parse(localStorage.getItem('leaflens-latest-analysis-v1')) || null; } catch { return null; } });
  const [history, setHistory] = useState(() => { try { const v = JSON.parse(localStorage.getItem('leaflens-scans-v1')); return Array.isArray(v) ? v : []; } catch { return []; } });
  useEffect(() => { try { localStorage.setItem('leaflens-scans-v1', JSON.stringify(history.slice(0, 20))); } catch { /* Optional browser storage or API access may be unavailable. */ } }, [history]);
  useEffect(() => { try { if (latestAnalysis) localStorage.setItem('leaflens-latest-analysis-v1', JSON.stringify(latestAnalysis)); else localStorage.removeItem('leaflens-latest-analysis-v1'); } catch { /* Optional browser storage or API access may be unavailable. */ } }, [latestAnalysis]);
  function recordScan(a) {
    if (!a) { setLatestAnalysis(null); return; }
    setLatestAnalysis(a);
    const r = a?.combined_report || {};
    const prediction = a?.classifier?.prediction;
    const issue = r.verified_disease || prediction?.class || r.likely_issue || 'Plant check';
    const score = typeof prediction?.confidence === 'number' ? Math.round(prediction.confidence) : scoreFrom(r);
    setHistory(h => [{ id: `${Date.now()}-${Math.random().toString(36).slice(2,7)}`, ts: Date.now(), issue, score, status: a?.verification_status || r?.verification_status || 'classifier_only', analysis: a }, ...h].slice(0, 20));
  }
  function openHistoryEntry(entry) {
    if (!entry?.analysis) { setNotice('This older entry only contains a summary. Upload the photo again for a full report.'); navigate('scan'); return; }
    setLatestAnalysis(entry.analysis);
    navigate('scan');
  }
  const [plants, setPlants] = useState(readSavedPlants);
  const [selectedArticle, setSelectedArticle] = useState(null);
  const [notice, setNotice] = useState('');
  const [mobileNav, setMobileNav] = useState(false);
  const [adding, setAdding] = useState(false);
  const [pendingPlantName, setPendingPlantName] = useState('');
  const [pendingSpecies, setPendingSpecies] = useState('');
  useReveal(`${view}-${page}-${plants.length}`);

  useEffect(() => {
    const onKey = e => { if (e.key === 'Escape') { setSelectedArticle(null); setAdding(false); setMobileNav(false); } };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);
  useEffect(() => { document.body.style.overflow = (selectedArticle || adding) ? 'hidden' : ''; }, [selectedArticle, adding]);
  useEffect(() => { if (!notice) return; const t = setTimeout(() => setNotice(''), 4000); return () => clearTimeout(t); }, [notice]);

  useEffect(() => {
    try { localStorage.setItem('leaflens-plants-v1', JSON.stringify(plants)); } catch { /* storage may be unavailable */ }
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

  function addPlant(initialName = '', species = '') {
    // Buttons pass a click event here, so only accept real strings.
    setPendingPlantName(typeof initialName === 'string' ? initialName : '');
    setPendingSpecies(typeof species === 'string' ? species : '');
    setAdding(true);
  }

  function closeAddPlant() {
    setAdding(false);
    setPendingPlantName('');
    setPendingSpecies('');
  }

  function savePlant(name, room) {
    const clean = String(name || '').trim().slice(0, 60);
    if (!clean) return;
    const fromScan = Boolean(pendingPlantName);
    const species = pendingSpecies;
    const issue = latestAnalysis?.combined_report?.likely_issue;
    closeAddPlant();
    setView('app');
    navigate('garden');
    if (plants.some(p => String(p.name).trim().toLowerCase() === clean.toLowerCase())) {
      setNotice(`${clean} is already in your garden.`);
      return;
    }
    const scanNote = [species, issue ? `Scan: ${issue}` : ''].filter(Boolean).join(' \u00b7 ');
    const newPlant = {
      id: `plant-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
      name: clean,
      room,
      water: 'Set a routine',
      image: IMAGES.pot,
      note: fromScan ? (scanNote || 'Added from your plant check') : 'Added to your plant collection',
      watered: false,
      lastWateredAt: null,
    };
    setPlants(prev => [newPlant, ...prev]);
    setNotice(`${clean} has been added to your garden.`);
  }

  function toggleWater(id) {
    const plant = plants.find(p => p.id === id);
    setPlants(prev => prev.map(p => p.id === id ? { ...p, watered: !p.watered, lastWateredAt: !p.watered ? Date.now() : null } : p));
    if (plant) setNotice(plant.watered ? `${plant.name}: watering reminder marked as still pending.` : `${plant.name} marked as watered today.`);
  }
  function removePlant(id) {
    const plant = plants.find(p => p.id === id);
    if (!plant || !window.confirm(`Remove ${plant.name} from My Plants?`)) return;
    setPlants(prev => prev.filter(p => p.id !== id));
    setNotice(`${plant.name} was removed from your garden.`);
  }

  return (
    <div className="app-root">
      {view === 'landing' ? (
        <Landing onEnter={() => enterApp('home')} onScan={() => enterApp('scan')} onResources={() => enterApp('library')} />
      ) : (
        <div className="workspace">
          <header className="workspace-header">
            <button className="brand-lockup" onClick={() => navigate('home')} aria-label="LeafLensAI overview">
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
              <span className="status-chip"><i /> YOUR PLANT STUDIO</span>
              <div className="profile-orb">🌱</div>
            </div>
            <button className="mobile-menu-button" onClick={() => setMobileNav(v => !v)} aria-label="Toggle navigation">{mobileNav ? <X /> : <Menu />}</button>
          </header>
          {mobileNav && <div className="mobile-nav-panel">{NAV.map(item => { const Icon = item.icon; return <button key={item.id} className={page === item.id ? 'active' : ''} onClick={() => navigate(item.id)}><Icon size={19}/>{item.label}</button>; })}</div>}

          <main className="workspace-main">
            {notice && <div className="global-notice"><CheckCircle2 size={18}/>{notice}<button onClick={() => setNotice('')}><X size={17}/></button></div>}
            {page === 'home' && <Overview history={history} onClearHistory={() => setHistory([])} onOpenHistory={openHistoryEntry} plants={plants} onNavigate={navigate} onAddPlant={addPlant} />}
            {page === 'scan' && <PlantCheck onAskBuddy={() => navigate('buddy')} onAddToGarden={addPlant} analysis={latestAnalysis} setAnalysis={recordScan} />}
            {page === 'garden' && <MyGarden plants={plants} onAddPlant={addPlant} onWater={toggleWater} onRemove={removePlant} onScan={() => navigate('scan')} />}
            {page === 'library' && <CareLibrary onArticle={setSelectedArticle} />}
            {page === 'buddy' && <ErrorBoundary key="buddy"><PlantBuddy analysis={latestAnalysis} /></ErrorBoundary>}
          </main>
          <footer className="workspace-footer"><span>LEAFLENSAI <i>✳</i> GROW GOOD THINGS.</span><span>PLANT CARE, WITH A CLOSER LOOK.</span><span>© 2026</span></footer>
          <MobileTabBar page={page} onNavigate={navigate} />
        </div>
      )}
      <FX onNavigate={navigate} onAddPlant={addPlant} />
      {adding && <AddPlantDialog initialName={pendingPlantName} onSave={savePlant} onClose={closeAddPlant} />}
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
          <h1>SEE THE SYMPTOMS.<br /><span>FIND THE CAUSE.</span><br />SAVE THE LEAF.</h1>
          <p>Evidence before advice. Observe the signs, understand what they mean, and make better decisions for every leaf.</p>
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
          <div className="experience-panel panel-scan"><div className="panel-copy"><span>02 / A CLOSER LOOK</span><h3>Understand<br /><em>what you see.</em></h3><p>Turn a leaf photo into observations and sensible next steps.</p></div><div className="scan-photo"><img loading="lazy" decoding="async" src={IMAGES.leaves} alt="Close-up of leafy foliage"/><div className="scan-frame"><i/><i/><i/><i/></div><div className="scan-glass-card"><span>YOUR PLANT CHECK</span><b>A clearer picture starts here.</b><div className="fake-progress"><i/></div></div></div></div>
        </div>
        <div className="bottom-callout"><div><span className="eyebrow">YOUR PLANT ERA STARTS HERE</span><h3>Ready to grow<br /><em>something good?</em></h3></div><button className="btn-primary" onClick={onEnter}>Enter LeafLensAI <ArrowUpRight size={17}/></button></div>
      </section>
      <section className="landing-resource"><div><span className="eyebrow"><BookOpen size={15}/> THE GROWING GUIDE</span><h2>A little knowledge<br /><em>goes a long way.</em></h2><p>Find approachable guides for watering, light, pests, repotting and those mysterious leaves.</p></div><button className="btn-primary" onClick={onResources}>Explore the care library <ArrowUpRight size={17}/></button><div className="resource-leaves"><Leaf/><Leaf/><Leaf/></div></section>
      <footer className="landing-footer"><button className="landing-logo" onClick={onEnter}><span><Sprout size={22}/></span> LEAFLENS<span className="logo-ai">AI.</span></button><span>GROW GOOD THINGS. TAKE NOTHING FOR GRANTED.</span><span>© LEAFLENSAI 2026</span></footer>
    </div>
  );
}

function PhonePreview() {
  return <div className="mock-phone"><div className="mock-notch"/><div className="mock-status"><span>9:41</span><span>● ▮ ▰</span></div><div className="mock-greeting">YOUR LITTLE GREEN CORNER</div><div className="mock-title">What are we<br/><em>growing today?</em></div><div className="mock-search"><Search size={14}/> Search plants or problems...</div><div className="mock-feature" style={{ backgroundImage: `linear-gradient(90deg,#1e4132d9,#1e413200),url(${IMAGES.monstera})` }}><span>YOUR NEW FAVOURITE TOOL</span><b>Plant check</b><small>Take a closer look</small></div><div className="mock-shortcuts"><span><Droplets/>Water</span><span><Sun/>Light</span><span><ScanLine/>Check</span></div><div className="mock-list-title">YOUR PLANTS <small>See all</small></div><div className="mock-plant"><img loading="lazy" decoding="async" src={IMAGES.fern}/><b>Little Fern</b><small>Doing well</small></div><div className="mock-plant"><img loading="lazy" decoding="async" src={IMAGES.fiddle}/><b>Fiddle-leaf fig</b><small>Needs a check-in</small></div></div>;
}
function PhoneGarden() {
  return <div className="garden-phone"><div className="mini-notch"/><div className="garden-phone-time">9:41 <span>● ▰</span></div><span className="garden-phone-greet">Hey, green thumb!</span><b className="garden-phone-title">Your garden <em>(03)</em></b>{[[IMAGES.monstera,'Monstera','2 days'],[IMAGES.fern,'Boston fern','Today'],[IMAGES.fiddle,'Fiddle-leaf fig','5 days']].map(([img,name,time])=><div className="phone-plant-row" key={name}><img loading="lazy" decoding="async" src={img}/><b>{name}</b><span>{time}</span></div>)}<div className="phone-dock">⌂ ◉ ♡ ◎</div></div>;
}

function WorkspaceTitle({ eyebrow, title, accent, description, action }) {
  return <div className="page-heading"><div><span className="eyebrow"><span className="eyebrow-dash"/>{eyebrow}</span><h1>{title}<br/><em>{accent}</em></h1><p>{description}</p></div>{action}</div>;
}

function Overview({ history = [], onClearHistory, onOpenHistory, plants, onNavigate, onAddPlant }) {
  const featured = plants.slice(0, 3);
  return <div className="page-view overview-page">
    <WorkspaceTitle eyebrow="YOUR OWN LITTLE GREENHOUSE" title={greeting()} accent="what are we growing?" description="A little check-in can make a big difference. Find a care guide, scan a leaf or spend a minute with your green crew." action={<div className="today-badge"><Sun size={21}/><span><b>A fresh start</b><small>One plant at a time</small></span></div>}/>
    <div className="overview-hero"><div className="overview-hero-copy"><span className="eyebrow eyebrow-light">YOUR NEW FAVOURITE PLANT TOOL</span><h2>Something on<br/>your plant's <em>mind?</em></h2><p>Share a photo and get a thoughtful plant-health check, with practical next steps you can actually use.</p><button className="btn-cream" onClick={() => onNavigate('scan')}>Check a leaf <ArrowUpRight size={17}/></button></div><div className="overview-hero-image" style={{ backgroundImage: `url(${IMAGES.monstera})` }}><div className="image-label"><ScanLine size={17}/> A CLOSER LOOK</div></div></div>
    <WeatherCard />
    <ScanHistory history={history} onNavigate={onNavigate} onClear={onClearHistory} onOpen={onOpenHistory} />
    <div className="stats-row"><div className="stat-tile"><b>{plants.length}</b><span>PLANTS IN YOUR GARDEN</span></div><div className="stat-tile accent"><b>{plants.filter(p => !p.watered).length}</b><span>CARE CHECKS PENDING</span></div><div className="stat-tile"><b>{plants.filter(p => p.watered).length}</b><span>WATERED TODAY</span></div></div>
    <div className="section-heading-row"><div><span className="eyebrow">MAKE YOURSELF AT HOME</span><h2>Your quick picks.</h2></div><span className="section-aside">USEFUL THINGS, RIGHT THIS WAY</span></div>
    <div className="shortcut-grid"><button className="shortcut-card shortcut-peach" onClick={() => onNavigate('scan')}><span><ScanLine/></span><b>Check a leaf</b><small>Look for visible signs</small><ArrowUpRight className="shortcut-arrow"/></button><button className="shortcut-card shortcut-sage" onClick={() => onNavigate('garden')}><span><Sprout/></span><b>My plants</b><small>Visit your green crew</small><ArrowUpRight className="shortcut-arrow"/></button><button className="shortcut-card shortcut-cream" onClick={() => onNavigate('library')}><span><BookOpen/></span><b>Care library</b><small>Find your plant answers</small><ArrowUpRight className="shortcut-arrow"/></button><button className="shortcut-card shortcut-olive" onClick={() => onNavigate('buddy')}><span><MessageCircle/></span><b>Ask Plant Buddy</b><small>Curiosity welcome</small><ArrowUpRight className="shortcut-arrow"/></button></div>
    <div className="section-heading-row plants-heading"><div><span className="eyebrow">THE PLANTS YOU'RE ROOTING FOR</span><h2>Your green crew.</h2></div><button className="text-action" onClick={() => onNavigate('garden')}>See your garden <ArrowRight size={16}/></button></div>
    <div className="home-plant-grid">{featured.map(plant => <PlantCard key={plant.id} plant={plant} onOpen={() => onNavigate('garden')}/>) }<button className="add-plant-tile" onClick={onAddPlant}><span><Plus size={26}/></span><b>Make room for one more.</b><small>Add a plant to your collection</small></button></div>
    <div className="overview-bottom-grid"><div className="quote-card"><span className="eyebrow">A LITTLE PLANT WISDOM</span><p>“To plant a garden is to believe in tomorrow.”</p><small>— AUDREY HEPBURN</small></div><div className="resource-promo"><div><span className="eyebrow">NEED A QUICK ANSWER?</span><h3>Good care starts<br/>with <em>good questions.</em></h3><button className="text-action" onClick={() => onNavigate('library')}>Visit the growing guide <ArrowRight size={16}/></button></div><div className="resource-icon"><BookOpen size={43}/></div></div></div>
  </div>;
}

function PlantCard({ plant, onOpen }) {
  return <article className="home-plant-card"><button className="plant-image-button" onClick={onOpen}><img loading="lazy" decoding="async" src={plant.image} alt={plant.name}/><span className="plant-tag">IN YOUR GARDEN</span><span className="plant-open"><ArrowUpRight size={17}/></span></button><div className="home-plant-info"><div><h3>{plant.name}</h3><p>{plant.room} · {plant.note}</p></div><span className="water-label"><Droplets size={14}/>{plant.water}</span></div></article>;
}

async function shrinkImage(file, maxSide = 1600, quality = 0.85) {
  try {
    const bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' });
    const scale = Math.min(1, maxSide / Math.max(bitmap.width, bitmap.height));
    const w = Math.round(bitmap.width * scale), h = Math.round(bitmap.height * scale);
    const canvas = document.createElement('canvas');
    canvas.width = w; canvas.height = h;
    canvas.getContext('2d').drawImage(bitmap, 0, 0, w, h);
    if (bitmap.close) bitmap.close();
    const blob = await new Promise(res => canvas.toBlob(res, 'image/jpeg', quality));
    if (!blob) return file;
    return new File([blob], (file.name || 'leaf').replace(/\.[^.]+$/, '') + '.jpg', { type: 'image/jpeg' });
  } catch {
    return file;
  }
}

function PlantCheck({ onAskBuddy, onAddToGarden, analysis, setAnalysis }) {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState('');
  const [plantName, setPlantName] = useState('');
  const [symptoms, setSymptoms] = useState('');
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const input = useRef(null);
  const cameraInput = useRef(null);
  const [stage, setStage] = useState(0);
  useEffect(() => { if (!loading) { setStage(0); return; } const t = setInterval(() => setStage(s => Math.min(s + 1, 3)), 2200); return () => clearInterval(t); }, [loading]);

  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);

  function selectFile(selected) {
    if (!selected) return;
    const looksLikeImage = (selected.type || '').startsWith('image/') || /\.(jpe?g|png|webp|heic|heif|gif|bmp)$/i.test(selected.name || '');
    if (!looksLikeImage) { setError('Please upload a JPG, PNG or WEBP image.'); return; }
    if (selected.size > 30 * 1024 * 1024) { setError('Please choose an image smaller than 30 MB.'); return; }
    setFile(selected);
    setPreview(URL.createObjectURL(selected));
    setAnalysis(null);
    setError('');
  }

  async function runAnalysis() {
    if (!file) { setError('Choose a photo of your plant first.'); return; }
    setLoading(true); setError(''); setAnalysis(null);
    const body = new FormData();
    body.append('file', await shrinkImage(file));
    body.append('plant_name', plantName);
    body.append('symptoms', symptoms);
    try {
      const response = await fetch(`${API_BASE}/analyze`, { method: 'POST', body });
      const data = await response.json();
      if (!response.ok) throw new Error('We could not complete this plant check. Please try another clear photo.');
      if (!data?.classifier?.prediction?.class) throw new Error('The image could not be analysed. Please try another clear leaf photo.');
      setAnalysis(data);
    } catch {
      setError('We could not complete this scan. Check the photo and try again.');
    } finally { setLoading(false); }
  }


  return <div className="page-view check-page">
    <WorkspaceTitle eyebrow="LEAFLENSAI SCAN STUDIO" title="Every leaf has" accent="a story to tell." description="Share a clear photo and tell us what you've noticed. We'll look at the visible details and help you figure out a sensible next step." action={<div className="scan-step-count"><b>01</b><span>YOUR PLANT CHECK</span></div>}/>
    <div className="check-layout">
      <section className="check-form-card">
        <div className="form-card-heading"><div><span className="eyebrow">FIRST, THE PHOTO</span><h2>Let's meet your leaf.</h2><p>A sharp, well-lit image gives the model its best chance.</p></div><div className="camera-bubble"><Camera size={23}/></div></div>
        <input ref={input} className="visually-hidden" type="file" accept="image/*" onChange={e => { selectFile(e.target.files?.[0]); e.target.value = ''; }}/>
        <input ref={cameraInput} className="visually-hidden" type="file" accept="image/*" capture="environment" onChange={e => { selectFile(e.target.files?.[0]); e.target.value = ''; }}/>
        {!preview ? <div className={`drop-area ${dragging ? 'dragging' : ''}`} role="button" tabIndex="0" onClick={() => input.current?.click()} onKeyDown={e => e.key === 'Enter' && input.current?.click()} onDragOver={e => {e.preventDefault();setDragging(true);}} onDragLeave={() => setDragging(false)} onDrop={e => {e.preventDefault();setDragging(false);selectFile(e.dataTransfer.files?.[0]);}}><div className="upload-art"><ImagePlus size={34}/><span>✳</span></div><h3>Drop your photo here.</h3><p>Pick one from your gallery or take a new one.</p><div className="upload-actions"><button type="button" className="btn-upload"><Upload size={17}/> From gallery</button><button type="button" className="btn-upload" onClick={e => { e.stopPropagation(); cameraInput.current?.click(); }} onKeyDown={e => e.stopPropagation()}><Camera size={17}/> Take a photo</button></div><small>JPG · PNG · WEBP &nbsp; / &nbsp; UP TO 12 MB</small></div> : <div className={`chosen-image ${loading ? 'scanning' : ''}`}><img loading="lazy" decoding="async" src={preview} alt="Selected plant"/><div className="chosen-label"><CheckCircle2 size={16}/> LEAF IMAGE READY</div><button onClick={() => {setFile(null);setPreview('');setAnalysis(null);if(input.current)input.current.value='';}} aria-label="Remove selected photo"><X size={18}/></button></div>}
        <div className="form-fields"><label>WHAT PLANT IS IT? <span>OPTIONAL</span><input value={plantName} onChange={e => setPlantName(e.target.value)} placeholder="e.g. Tomato, Monstera, Rose..."/></label><label>WHAT HAVE YOU NOTICED? <span>OPTIONAL</span><textarea rows="3" value={symptoms} onChange={e => setSymptoms(e.target.value)} placeholder="Yellow leaves, tiny spots, curling, drooping..."/></label></div>
        {loading && <div className="scan-progress" role="status" aria-live="polite">{['Inspecting your photo','Reading visible signs','Comparing possible causes','Writing your care plan'].map((t,i) => <div key={t} className={i < stage ? 'done' : i === stage ? 'on' : ''}><i/>{t}</div>)}</div>}
        {error && <div className="inline-error" role="alert"><AlertCircle size={18}/>{error}</div>}
        <button className="btn-primary analyze-button" disabled={!file || loading} onClick={runAnalysis}>{loading ? <><RefreshCw className="spin" size={18}/> Taking a closer look...</> : <><Sparkles size={18}/> Scan this leaf <ArrowUpRight size={18}/></>}</button>
        <p className="privacy-note"><ShieldCheck size={15}/> AI-assisted guidance, not a confirmed diagnosis.</p>
      </section>
      <aside className="check-aside"><div className="aside-visual" style={{ backgroundImage: `linear-gradient(180deg,#19392d05,#19392db8),url(${IMAGES.fern})` }}><span className="aside-floating-pill"><Sparkles size={14}/> A LITTLE MORE CLARITY</span><div><b>Care starts<br/>with noticing.</b><small>Look closely. Learn gently. Grow confidently.</small></div></div><div className="check-tip"><Lightbulb size={22}/><div><b>Photo tip</b><p>Try natural daylight, show the whole affected leaf, and include both sides when possible.</p></div></div><div className="check-steps"><span className="eyebrow">WHAT HAPPENS NEXT</span><div><span>01</span><p><b>We inspect the image</b><small>Visible signs and plant details are examined.</small></p></div><div><span>02</span><p><b>We make sense of the clues</b><small>Possible explanations are compared carefully.</small></p></div><div><span>03</span><p><b>You get practical next steps</b><small>Low-risk care guidance, not guesswork.</small></p></div></div></aside>
    </div>
    {analysis && <PlantReport result={analysis} onAskBuddy={onAskBuddy} onAddToGarden={onAddToGarden}/>}
  </div>;
}

function PlantReport({ result, onAskBuddy, onAddToGarden }) {
  const report = result.combined_report || {};
  const classifier = result.classifier || {};
  const prediction = classifier.prediction || {};
  const quickOnly = !result.analysis_complete || !result.combined_report;
  const status = report.verification_status || (quickOnly ? 'classifier_only' : 'inconclusive');
  const good = status === 'verified';
  const notPlant = status === 'not_a_plant';
  const healthy = report.health === 'healthy';
  const plant = String(report.plant || result.gemini_analysis?.plant_identification || '').trim();
  const conditions = Array.isArray(report.conditions) ? report.conditions.slice(0, 3) : [];
  const actions = Array.isArray(report.recommended_actions) ? report.recommended_actions : [];
  const quickLabel = toTitle(prediction.class || 'Plant condition unavailable');
  const headline = quickOnly ? quickLabel : notPlant ? 'No plant found in this photo' : (report.likely_issue || 'We need a clearer look');
  const canAddPlant = !quickOnly && !notPlant && plant && !/unknown|not certain|not provided|unclear/i.test(plant);
  const summary = quickOnly
    ? 'This is a quick estimate from our plant model. A detailed check is not available right now, so please try again in a moment.'
    : (report.report_summary || '');
  const levelLabel = quickOnly ? 'QUICK ESTIMATE' : notPlant ? 'NO PLANT FOUND' : good ? `${String(report.overall_confidence || 'moderate').toUpperCase()} CONFIDENCE` : 'BEST GUESS';
  const likeClass = l => String(l || '').toLowerCase();
  return <section className="plant-report">
    <div className="report-heading">
      <div><span className="eyebrow">YOUR PLANT CHECK-IN</span><h2>{healthy ? <>Good news, <em>looking healthy.</em></> : notPlant ? <>Let's try <em>another photo.</em></> : <>Here's what <em>we found.</em></>}</h2>{plant && !notPlant && !quickOnly && <p>{plant}</p>}</div>
      <span className={`report-complete ${good ? '' : 'report-review'}`}>{good ? <CheckCircle2 size={17}/> : <ShieldCheck size={17}/>} {levelLabel}</span>
    </div>
    <div className={`report-hero-card model-result-card ${good ? 'verified-result' : 'unverified-result'}`}>
      <div className="report-hero-symbol">{healthy ? <Leaf size={31}/> : good ? <Bug size={31}/> : <ShieldCheck size={31}/>}</div>
      <div><span>{healthy ? 'PLANT HEALTH' : notPlant ? 'PHOTO CHECK' : 'MOST LIKELY ISSUE'}</span><h3>{toTitle(headline)}</h3>{summary && <p>{summary}</p>}</div>
    </div>
    {!good && !quickOnly && (report.photo_tip || notPlant) && <div className="verification-warning"><ShieldCheck size={20}/><div><b>{notPlant ? 'Try a leaf or plant photo' : 'For a sharper answer'}</b><p>{notPlant ? 'Take a clear, well-lit photo of the plant or an affected leaf.' : report.photo_tip}</p></div></div>}
    {conditions.length > 0 && !healthy && !notPlant && <div className="report-block"><div className="report-block-heading"><div><span className="eyebrow">WHAT IT COULD BE</span><h3>Top possibilities.</h3></div></div><div className="model-alternatives">{conditions.map((c,i)=><div key={i}><span><b>{c.name}</b>{c.why ? ` · ${c.why}` : ''}</span><b>{toTitle(c.likelihood || '')}</b><i><span style={{width: likeClass(c.likelihood)==='high' ? '85%' : likeClass(c.likelihood)==='moderate' ? '55%' : '28%'}}/></i></div>)}</div></div>}
    {actions.length > 0 && <div className="care-plan-card"><div className="care-plan-intro"><span className="eyebrow eyebrow-light">{healthy ? 'KEEP IT THRIVING' : 'WHAT TO DO NEXT'}</span><h3>Care for your<br/><em>plant gently.</em></h3><p>Simple steps you can start today.</p></div><div className="care-action-list">{actions.map((item,i)=><div className="care-action" key={i}><span className="care-number">{String(item.step || i+1).padStart(2,'0')}</span><div><b>{item.title}</b><p>{item.details}</p>{item.priority && <small>{toTitle(item.priority)} PRIORITY</small>}</div></div>)}</div></div>}
    {(report.prevention_tips?.length > 0 || report.monitoring_plan?.length > 0 || report.avoid_for_now?.length > 0 || report.when_to_seek_expert) && <div className="insight-grid insight-grid-followup">
      {report.prevention_tips?.length > 0 && <div className="insight-card"><span className="eyebrow">PREVENTION</span><h3>Help reduce risk.</h3><ul>{report.prevention_tips.map((item,i)=><li key={i}>{item}</li>)}</ul></div>}
      {report.monitoring_plan?.length > 0 && <div className="insight-card"><span className="eyebrow">WHAT TO WATCH</span><h3>Next few days.</h3><ul>{report.monitoring_plan.map((item,i)=><li key={i}>{item}</li>)}</ul></div>}
      {report.avoid_for_now?.length > 0 && <div className="insight-card insight-card-soft"><span className="eyebrow">AVOID FOR NOW</span><h3>Give it a break.</h3><ul>{report.avoid_for_now.map((item,i)=><li key={i}>{item}</li>)}</ul></div>}
      {report.when_to_seek_expert && <div className="insight-card insight-card-soft"><span className="eyebrow">WHEN TO GET HELP</span><h3>Bring in an expert.</h3><p>{report.when_to_seek_expert}</p></div>}
    </div>}
    <div className="report-actions"><button onClick={() => navigator.clipboard?.writeText(`${toTitle(headline)}${plant ? ` (${plant})` : ''}${summary ? ` - ${summary}` : ''}`)}>Copy result</button><button onClick={() => window.print()}>Print result</button><button onClick={onAskBuddy}>Ask Plant Buddy <MessageCircle size={15}/></button>{canAddPlant && <button onClick={() => { const m = plant.match(/^(.*?)\s*\((.*?)\)\s*$/); onAddToGarden(m ? m[1] : plant, m ? m[2] : ''); }}>Add to My Plants <Plus size={15}/></button>}</div>
    <p className="model-disclaimer"><ShieldCheck size={15}/> AI-assisted guidance, not a confirmed diagnosis. For valuable or badly affected plants, check with a local plant expert.</p>
  </section>;
}

function MyGarden({ plants, onAddPlant, onWater, onRemove, onScan }) {
  return <div className="page-view garden-page"><WorkspaceTitle eyebrow="YOUR PERSONAL PLANT COLLECTION" title="Meet your" accent="green crew." description="A little home for the plants you're growing, the care you're learning and the moments worth remembering." action={<button className="btn-primary" onClick={onAddPlant}><Plus size={17}/> Add a plant</button>}/><div className="garden-banner" style={{ backgroundImage: `linear-gradient(90deg,#1f4133d9,#1f413300),url(${IMAGES.greenhouse})` }}><div><span className="eyebrow eyebrow-light">A COLLECTION IN PROGRESS</span><h2>Room to grow.<br/><em>Always.</em></h2><p>Every new leaf is a little win.</p></div><span className="garden-count">{String(plants.length).padStart(2,'0')}<small>PLANTS IN YOUR SPACE</small></span></div><div className="progress-card"><div><span>Today's watering</span><span>{plants.filter(p => p.watered).length} / {plants.length}</span></div><div className="progress-track"><i style={{ width: `${plants.length ? plants.filter(p => p.watered).length / plants.length * 100 : 0}%` }}/></div></div><div className="section-heading-row garden-list-heading"><div><span className="eyebrow">YOUR PLANTS, YOUR PACE</span><h2>The collection.</h2></div><span className="section-aside">A LITTLE LOVE GOES A LONG WAY</span></div><div className="garden-collection">{plants.map(plant => <article className="collection-card" key={plant.id}><div className="collection-image"><img loading="lazy" decoding="async" src={plant.image} alt={plant.name}/><span className="garden-plant-status">{plant.watered ? 'WATERED TODAY' : 'CARE CHECK'}</span><button className="plant-remove" aria-label={`Remove ${plant.name}`} title="Remove plant" onClick={() => onRemove(plant.id)}><X size={16}/></button></div><div className="collection-info"><span className="eyebrow">{plant.room}</span><h3>{plant.name}</h3><p>{plant.note}</p><div className="collection-routine"><Droplets size={16}/><span>{plant.watered ? 'Watered today' : plant.water || 'Check soil before watering'}</span></div><button className={plant.watered ? 'water-done' : 'water-mark'} onClick={() => onWater(plant.id)}>{plant.watered ? <><Check size={16}/> Undo watering</> : <><Droplets size={16}/> Mark as watered</>}</button></div></article>)}<button className="collection-add" onClick={onAddPlant}><span><Plus size={30}/></span><h3>Make room<br/>for one more.</h3><p>Your next leafy friend is waiting.</p></button></div><div className="garden-journal-cta"><div><span className="eyebrow">START A LITTLE JOURNAL</span><h3>Notice the changes.<br/><em>Celebrate the growth.</em></h3><p>Take a plant photo now and compare it with a future check-in.</p><button className="btn-primary" onClick={onScan}>Start with a plant check <ArrowUpRight size={17}/></button></div><img loading="lazy" decoding="async" src={IMAGES.fern} alt="Fern leaves"/></div></div>;
}

function CareLibrary({ onArticle }) {
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState('Everything');
  const categories = ['Everything','The basics','Light & location','Plant problems','Seasonal care'];
  const filtered = useMemo(() => ARTICLES.filter(a => (category === 'Everything' || a.category === category) && `${a.title} ${a.desc} ${a.category} ${a.tag}`.toLowerCase().includes(query.toLowerCase())), [query, category]);
  return <div className="page-view library-page"><WorkspaceTitle eyebrow="THE LEAFLENSAI GROWING GUIDE" title="A little knowledge" accent="goes a long way." description="Approachable guides for the everyday questions, the mysterious leaves and the little rituals that help plants thrive." action={<div className="library-mark"><BookOpen size={27}/><span>THE<br/>GROWING<br/>GUIDE</span></div>}/><div className="library-hero"><div><span className="eyebrow eyebrow-light">LEARN SOMETHING LEAFY</span><h2>Good care starts<br/>with <em>good questions.</em></h2><p>Small, useful reads for growing with a little more confidence.</p></div><img loading="lazy" decoding="async" src={IMAGES.pot} alt="A plant in a pot"/></div><div className="library-toolbar"><div className="library-search"><Search size={19}/><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Search watering, yellow leaves, light..."/><span>{filtered.length} GUIDES</span></div><div className="category-filters">{categories.map(item => <button key={item} className={category === item ? 'selected' : ''} onClick={() => setCategory(item)}>{item}</button>)}</div></div><div className="resource-grid">{filtered.map((article,i) => <ResourceCard key={article.id} article={article} featured={i===0 && category==='Everything' && !query} onClick={() => onArticle(article)}/>)}</div>{filtered.length===0 && <div className="empty-state"><Search size={35}/><h3>No guides found just yet.</h3><p>Try a different search or pick another topic.</p></div>}<div className="library-note"><Lightbulb size={24}/><div><b>A gentle reminder</b><p>Plant care isn't one-size-fits-all. Use these guides as a starting point, then notice what works for your plant and its environment.</p></div></div></div>;
}

function ResourceCard({ article, featured, onClick }) {
  return <button className={`resource-card ${featured ? 'resource-featured' : ''}`} onClick={onClick}><div className="resource-image"><img loading="lazy" decoding="async" src={article.image} alt=""/><span>{article.tag}</span><i><ArrowUpRight size={18}/></i></div><div className="resource-copy"><span>{article.category} <b>·</b> {article.time}</span><h3>{article.title}</h3><p>{article.desc}</p><strong>Read the guide <ArrowRight size={15}/></strong></div></button>;
}

function ArticleModal({ article, onClose }) {
  const Icon = article.icon;
  return <div className="modal-backdrop" role="presentation" onMouseDown={e => e.target===e.currentTarget && onClose()}><article className="article-modal"><button className="modal-close" onClick={onClose} aria-label="Close article"><X/></button><img loading="lazy" decoding="async" src={article.image} alt=""/><div className="article-content"><span className="eyebrow"><Icon size={15}/>{article.category} · {article.time}</span><h2>{article.title}</h2><p className="article-lede">{article.desc}</p><p>Start by observing the plant rather than following a strict rule. Notice the condition of the leaves, the moisture of the soil, the amount of light the plant receives and whether anything has changed recently.</p><ul className="key-points">{(POINTS[article.tag] || []).map(t => <li key={t}>{t}</li>)}</ul><h3>What to look for</h3><p>Check the plant gently and compare more than one sign. A single yellow leaf, for example, can have several explanations. Look for patterns across the plant and keep notes about when changes appear.</p><h3>A sensible next step</h3><p>Make one small adjustment at a time, then give the plant a little time to respond. Avoid stacking treatments or making several big changes at once. If symptoms spread or become severe, ask a qualified local plant-care professional for help.</p><div className="article-takeaway"><Sparkles size={20}/><p><b>The little takeaway:</b> consistency and observation beat guesswork. Your plant will tell you more when you give it time.</p></div><button className="btn-primary" onClick={onClose}>Back to the care library <ArrowLeft size={17}/></button></div></article></div>;
}

function PlantBuddy({ analysis }) {
  const [messages, setMessages] = useState([{
    role: "assistant",
    content: "Welcome to your growing space. 🌱 I'm Plant Buddy. Tell me what's happening with your plant and let's work it out together."
  }]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, busy]);

  async function send(text = input) {
    const question = text.trim();
    if (!question || busy) return;

    const next = [...messages, { role: "user", content: question }];
    setMessages(next);
    setInput("");
    setBusy(true);
    setError("");

    try {
      const response = await fetch(`${API_BASE}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: question,
          history: next.slice(-10),
          report: analysis ? {
            verification_status: analysis.verification_status,
            classifier_prediction: analysis.classifier?.prediction || null,
            visual_check: analysis.gemini_analysis || null,
            verified_report: analysis.combined_report || null
          } : null
        })
      });

      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || `Server error ${response.status}`);
      if (!data.reply) throw new Error("The assistant returned an empty response.");

      setMessages(prev => [...prev, { role: "assistant", content: data.reply }]);
    } catch (e) {
      setError(e.message || "Connection failed. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  const suggestions = [
    "Why are my leaves turning yellow?",
    "Am I watering my plant too much?",
    "How can I protect my plant from pests?",
    "How much sunlight does my plant need?"
  ];

  const plantName = analysis?.combined_report?.verified_disease ||
    analysis?.classifier?.prediction?.class;

  return (
    <div className="page-view buddy-page">
      <style>{`
        .buddy-page {max-width:1440px;margin:auto;padding-bottom:55px}
        .buddy-layout {display:grid;grid-template-columns:minmax(0,1.8fr) minmax(270px,.85fr);gap:22px;align-items:stretch}
        .chat-panel {display:flex;flex-direction:column;min-height:690px;border-radius:28px!important;overflow:hidden;background:rgba(255,255,252,.94)!important;border:1px solid rgba(255,255,255,.9);box-shadow:0 22px 65px rgba(36,65,43,.09)!important}
        .chat-header {padding:23px 26px;display:flex;align-items:center;gap:14px;background:linear-gradient(120deg,#e8f0e3,#f4f4e9);border-bottom:1px solid #e8ecdf}
        .buddy-avatar {width:48px;height:48px;border-radius:16px;background:#173f30;color:white;display:grid;place-items:center;box-shadow:0 7px 18px #173f3028}
        .chat-header b {display:block;font-size:17px;color:#183d2e}
        .chat-header span {display:block;font-size:10px;letter-spacing:1.2px;color:#7e8b78;margin-top:5px}
        .chat-powered {margin-left:auto!important;padding:9px 13px;border-radius:30px;background:#fff;color:#41634b!important;display:flex!important;align-items:center;gap:7px}
        .chat-context {margin:18px 20px 8px;padding:15px 17px;border-radius:17px;background:#f1f4e9;display:flex;gap:12px;align-items:center}
        .chat-context>span {width:38px;height:38px;border-radius:12px;background:#e0ead8;display:grid;place-items:center;color:#315c3f}
        .chat-context b {font-size:13px;color:#294634;display:block}
        .chat-context small {display:block;color:#899283;font-size:11px;margin-top:4px;line-height:1.5}
        .chat-thread {flex:1;min-height:300px;max-height:490px;overflow-y:auto;padding:22px 24px;display:flex;flex-direction:column;gap:18px;scrollbar-width:thin;scrollbar-color:#d5dfd0 transparent}
        .chat-row {display:flex;align-items:flex-end;gap:10px;max-width:88%;animation:buddy-in .25s ease-out}
        .chat-row.user {align-self:flex-end;justify-content:flex-end}
        .chat-row.assistant {align-self:flex-start}
        .chat-avatar {width:31px;height:31px;flex:none;border-radius:11px;background:#e8efe1;color:#315b3d;display:grid;place-items:center}
        .chat-bubble {padding:14px 17px;border-radius:19px 19px 19px 5px;background:#f0f2e8;color:#344437;font-size:13px;line-height:1.75;white-space:pre-wrap;overflow-wrap:anywhere;box-shadow:0 4px 14px #30452b08}
        .chat-row.user .chat-bubble {background:linear-gradient(135deg,#214f3b,#153d2e);color:white;border-radius:19px 19px 5px 19px}
        .typing {display:flex;gap:5px;align-items:center;padding:18px}
        .typing i {width:6px;height:6px;border-radius:50%;background:#66866b;animation:buddy-dot 1s infinite}
        .typing i:nth-child(2){animation-delay:.15s}.typing i:nth-child(3){animation-delay:.3s}
        .chat-compose {margin:10px 20px 0;padding:8px 9px 8px 18px;border:1px solid #e1e7da;border-radius:18px;background:white;display:flex;align-items:center;gap:10px;box-shadow:0 7px 24px #24432b0c}
        .chat-compose input {flex:1;min-width:0;border:0!important;outline:none!important;background:transparent!important;box-shadow:none!important;font-size:13px;color:#294334;padding:12px 0}
        .chat-compose button {width:43px;height:43px;border:0;border-radius:14px;background:#1d4a36;color:white;display:grid;place-items:center;cursor:pointer;transition:.2s}
        .chat-compose button:hover:not(:disabled){transform:translateY(-2px);background:#2b6549}
        .chat-compose button:disabled {opacity:.35;cursor:not-allowed}
        .chat-disclaimer {padding:0 22px 15px;color:#929b8d;font-size:10px}
        .chat-soft-note {margin:10px 20px 0;padding:11px 14px;border-radius:12px;background:#fff0e9;color:#a44e32;font-size:12px;display:flex;align-items:center;gap:8px}
        .chat-soft-note button {margin-left:auto;border:0;background:transparent;color:#88402b;text-decoration:underline;cursor:pointer}
        .buddy-sidebar {display:flex;flex-direction:column;gap:17px}
        .suggestion-card {padding:24px!important;border-radius:25px!important;background:#fffefa!important}
        .suggestion-card .eyebrow {font-size:10px;letter-spacing:1.4px;color:#8a947f}
        .suggestion-card h3 {font-size:25px!important;margin:10px 0 20px!important;color:#1d4432}
        .suggestion-card button {width:100%;min-height:52px;padding:12px 14px!important;margin:0 0 9px;border:1px solid #e5e9dc!important;border-radius:14px!important;background:#f8f8ef!important;color:#435443!important;display:flex;align-items:center;justify-content:space-between;text-align:left;font-size:12px;transition:.2s}
        .suggestion-card button:hover:not(:disabled) {transform:translateX(4px);border-color:#a9bda3!important;background:#edf3e8!important}
        .buddy-note {padding:24px!important;border-radius:23px!important;background:linear-gradient(140deg,#f8e9df,#f6eee6)!important}
        .buddy-note h3 {font-size:20px!important;color:#704d3d;margin:13px 0 8px!important}
        .buddy-note p {font-size:12px!important;line-height:1.8;color:#8a7569!important}
        .buddy-note-cream {background:linear-gradient(140deg,#edf0df,#f7f5e9)!important}
        .buddy-note-cream h3 {color:#34543c}
        @keyframes buddy-in {from{opacity:0;transform:translateY(7px)}to{opacity:1;transform:translateY(0)}}
        @keyframes buddy-dot {0%,60%,100%{transform:translateY(0);opacity:.45}30%{transform:translateY(-5px);opacity:1}}
        @media(max-width:850px){.buddy-layout{grid-template-columns:1fr}.chat-panel{min-height:620px}.buddy-sidebar{display:grid;grid-template-columns:1fr 1fr}.suggestion-card{grid-column:1/-1}}
        @media(max-width:520px){.buddy-sidebar{display:flex}.chat-panel{min-height:610px;border-radius:20px!important}.chat-thread{padding:16px 12px}.chat-row{max-width:95%}.chat-header{padding:17px}.chat-powered{display:none!important}}
      `}</style>

      <WorkspaceTitle
        eyebrow="A LITTLE HELP FOR YOUR GREEN SPACE"
        title="Grow better with"
        accent="Plant Buddy."
        description="Thoughtful plant-care guidance, one conversation at a time."
      />

      <div className="buddy-layout">
        <section className="chat-panel">
          <header className="chat-header">
            <div className="buddy-avatar"><Sprout size={25}/></div>
            <div>
              <b>Plant Buddy</b>
              <span>YOUR PERSONAL PLANT COMPANION</span>
            </div>
            <div className="chat-powered"><Sparkles size={15}/> READY TO HELP</div>
          </header>

          <div className="chat-context">
            <span><Leaf size={18}/></span>
            <div>
              <b>{plantName ? `Your latest scan · ${toTitle(plantName)}` : "Let's talk about your plants"}</b>
              <small>{plantName ? "Your latest plant scan can help guide this conversation." : "Share the plant type, what you noticed and when it started."}</small>
            </div>
          </div>

          <div className="chat-thread" aria-live="polite">
            {messages.map((m,i) => (
              <div className={`chat-row ${m.role}`} key={i}>
                {m.role === "assistant" && <span className="chat-avatar"><Sprout size={17}/></span>}
                <div className="chat-bubble">{m.content}</div>
              </div>
            ))}
            {busy && <div className="chat-row assistant"><span className="chat-avatar"><Sprout size={17}/></span><div className="chat-bubble typing"><i/><i/><i/></div></div>}
            <div ref={endRef}/>
          </div>

          {error && <div className="chat-soft-note"><AlertCircle size={15}/>{error}<button onClick={() => send(messages.at(-1)?.content || "")}>Retry</button></div>}

          <form className="chat-compose" onSubmit={e => {e.preventDefault();send();}}>
            <input value={input} onChange={e => setInput(e.target.value)} placeholder="Ask about your plant..." aria-label="Message Plant Buddy" disabled={busy}/>
            <button type="submit" disabled={!input.trim() || busy} aria-label="Send message"><Send size={18}/></button>
          </form>
          <p className="chat-disclaimer"><ShieldCheck size={13}/> Practical plant-care guidance. Always check symptoms before treating.</p>
        </section>

        <aside className="buddy-sidebar">
          <div className="suggestion-card">
            <span className="eyebrow">A GOOD PLACE TO START</span>
            <h3>What's on your mind?</h3>
            {suggestions.map((item,i) => <button key={i} disabled={busy} onClick={() => send(item)}>{item}<ArrowUpRight size={15}/></button>)}
          </div>
          <div className="buddy-note">
            <span>✳</span>
            <h3>Little details matter.</h3>
            <p>Tell me what changed, how often you water and where your plant lives. The clues help narrow things down.</p>
          </div>
          <div className="buddy-note buddy-note-cream">
            <BookOpen size={23}/>
            <h3>Grow your knowledge.</h3>
            <p>Explore the Care Library for simple guides to watering, sunlight, pests and healthy growth.</p>
          </div>
        </aside>
      </div>
    </div>
  );
}

function MobileTabBar({ page, onNavigate }) {
  return <nav className="mobile-tabbar">{NAV.map(item => { const Icon=item.icon; return <button key={item.id} className={page===item.id?'active':''} onClick={() => onNavigate(item.id)}><Icon size={20}/><span>{item.label}</span></button>; })}</nav>;
}

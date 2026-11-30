import {Component, Suspense, lazy, useEffect, useRef, useState} from 'react';
import type {ReactNode} from 'react';
import {createRoot} from 'react-dom/client';
import {BrowserRouter, NavLink, useLocation, useNavigate} from 'react-router-dom';
import {Icon} from './Icon';
import {useResearch, useConnection} from './state';
import './style.css';
import './theme.css';

const Atlas = lazy(() => import('./Atlas'));
const Knowledge = lazy(() => import('./Knowledge').then(m => ({default: m.Knowledge})));
const Micro = lazy(() => import('./MicroLab').then(m => ({default: m.MicroLab})));
const Studio = lazy(() => import('./Research').then(m => ({default: m.ResearchStudio})));
const Archive = lazy(() => import('./Research').then(m => ({default: m.ResearchArchive})));
const LoginPage = lazy(() => import('./LoginPage'));

const pages = [
  ['/', 'globe', '全球观测'],
  ['/diseases', 'book', '疾病图鉴'],
  ['/human', 'human', '人体探索'],
  ['/micro', 'micro', '显微实验室'],
  ['/studio', 'chart', '科研工作台'],
  ['/archive', 'archive', '研究档案'],
] as const;

class WorkspaceBoundary extends Component<{children: ReactNode}, {failed: boolean}> {
  state = {failed: false};
  static getDerivedStateFromError() {
    return {failed: true};
  }
  render() {
    return this.state.failed ? (
      <section className="page-loading" role="alert">
        <h1>工作区暂时无法打开</h1>
        <p>页面资源可能已更新，请刷新后重试。已保存的实验会保留；未保存的输入需要重新填写。</p>
        <button onClick={() => location.reload()}>刷新工作区</button>
      </section>
    ) : this.props.children;
  }
}

function App() {
  const location = useLocation();
  const navigate = useNavigate();
  const research = useResearch();
  const connection = useConnection();
  const [modal, setModal] = useState<'login' | 'sources' | null>(null);
  const [draftToken, setDraftToken] = useState('');
  const [draftName, setDraftName] = useState('');
  const [connectionError, setConnectionError] = useState('');
  const [connecting, setConnecting] = useState(false);
  const [sources, setSources] = useState<any>(null);
  const [navOpen, setNavOpen] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const atlas = location.pathname === '/';
  const loginPage = location.pathname === '/login';

  useEffect(() => {
    const element = dialog.current;
    if (!element) return;
    if (modal && !element.open) element.showModal();
    else if (!modal && element.open) element.close();
  }, [modal]);

  useEffect(() => {
    if (modal !== 'sources') return;
    Promise.all([
      fetch('/api/atlas/availability').then(r => { if (!r.ok) throw Error(); return r.json(); }),
      fetch('/api/atlas/source-status').then(r => { if (!r.ok) throw Error(); return r.json(); }),
    ])
      .then(([availability, status]) => setSources({...availability, source_status: status.sources}))
      .catch(() => setSources({error: true}));
  }, [modal]);

  useEffect(() => setNavOpen(false), [location.pathname]);

  useEffect(() => {
    const openLogin = () => {
      setConnectionError('');
      navigate('/login', {state: {from: location.pathname}});
    };
    window.addEventListener('pathos:login', openLogin);
    return () => window.removeEventListener('pathos:login', openLogin);
  }, [navigate, location.pathname]);

  async function login() {
    const token = draftToken.trim();
    if (!token) return;
    setConnecting(true);
    setConnectionError('');
    try {
      const response = await fetch('/api/projects?limit=1', {headers: {Authorization: 'Bearer ' + token}});
      if (!response.ok) throw Error(response.status === 401 ? '访问令牌无效' : '登录服务暂不可用');
      connection.login(token, draftName.trim() || '研究员');
      setDraftToken('');
      setDraftName('');
      setModal(null);
    } catch (error) {
      setConnectionError((error as Error).message);
    } finally {
      setConnecting(false);
    }
  }

  function logout() {
    connection.logout();
    setDraftToken('');
    setDraftName('');
    setConnectionError('');
    setModal(null);
    navigate('/login', {replace: true});
  }

  return (
    <div className={'app ' + (atlas ? 'is-atlas' : 'is-workspace') + (loginPage ? ' is-login' : '') + (navOpen ? ' nav-open' : '')}>
      <header className="app-header">
        <button className="nav-toggle" aria-label={navOpen ? '关闭导航' : '打开导航'} aria-expanded={navOpen} onClick={() => setNavOpen(v => !v)}>
          <Icon name={navOpen ? 'close' : 'menu'} size={20} />
        </button>
        <NavLink className="brand" to="/" aria-label="PATHOS 首页">PATHOS</NavLink>
        <span className="brand-description">Global Infectious Disease Observatory</span>
        <div className="header-actions">
          <button className="quiet" aria-label="数据与来源" onClick={() => setModal('sources')}>
            <Icon name="info" size={17} /><span>数据与来源</span>
          </button>
          <button
            aria-label={connection.token ? '账户与登录' : '登录系统'}
            className={'quiet login-trigger ' + (connection.token ? 'connected' : '')}
            onClick={() => { setConnectionError(''); if (connection.token) setModal('login'); else navigate('/login', {state: {from: location.pathname}}); }}
          >
            <Icon name="user" size={17} /><span>{connection.token ? (connection.username || '研究员') : '登录系统'}</span>
          </button>
        </div>
      </header>

      {navOpen && <button className="nav-backdrop" aria-label="关闭导航" onClick={() => setNavOpen(false)} />}
      <nav className={'rail ' + (navOpen ? 'open' : '')} aria-label="主导航">
        <div className="rail-heading">
          <span>PATHOS</span>
          <button className="icon-button" aria-label="关闭导航" onClick={() => setNavOpen(false)}><Icon name="close" size={18} /></button>
        </div>
        {pages.map(([path, icon, label]) => (
          <NavLink key={path} end={path === '/'} to={path} onClick={() => setNavOpen(false)}>
            <Icon name={icon} /><span>{label}</span>
          </NavLink>
        ))}
        <div className="rail-foot">研究与教学用途<br />非临床诊断</div>
      </nav>

      <main className="workspace">
        <WorkspaceBoundary key={location.pathname}>
          <Suspense fallback={<div className="page-loading" role="status">正在打开工作区…</div>}>
            {loginPage ? <LoginPage />
              : atlas ? <Atlas />
              : location.pathname === '/diseases' || location.pathname === '/human'
                ? <Knowledge human={location.pathname === '/human'} disease={research.disease} onDisease={name => research.set({disease: name})} />
                : location.pathname === '/micro' ? <Micro />
                  : location.pathname === '/studio' ? <Studio />
                    : location.pathname === '/archive' ? <Archive />
                      : <section className="pending"><h1>页面不存在</h1><p>请从侧边导航选择工作区。</p><NavLink to="/">返回全球观测</NavLink></section>}
          </Suspense>
        </WorkspaceBoundary>
      </main>

      <div className="research-purpose">研究与教学用途 · 非临床诊断</div>

      <dialog ref={dialog} className={'app-dialog ' + (modal === 'login' ? 'login-dialog' : 'sources-dialog')} onCancel={() => setModal(null)} onClick={e => { if (e.target === dialog.current) setModal(null); }}>
        <button className="dialog-close icon-button" aria-label="关闭对话框" onClick={() => setModal(null)}><Icon name="close" /></button>
        {modal === 'login' ? (
          <div className="login-layout">
            <div className="login-art">
              <span className="eyebrow">RESEARCH WORKSPACE</span>
              <h2>进入 PATHOS<br />研究系统</h2>
              <p>登录后可保存显微分析、科研回测与档案记录。</p>
              <small>研究与教学用途 · 非临床诊断</small>
            </div>
            <div className="login-panel">
              {connection.token ? (
                <>
                  <span className="eyebrow">已登录</span>
                  <h2>{connection.username || '研究员'}</h2>
                  <p className="login-account">研究服务已连接</p>
                  <p className="caption">访问令牌只保存在本次页面会话内存中，刷新页面后需要重新登录。</p>
                  <div className="dialog-actions">
                    <button onClick={logout}>退出登录</button>
                    <button className="primary" onClick={() => setModal(null)}>继续使用</button>
                  </div>
                </>
              ) : (
                <>
                  <span className="eyebrow">LOGIN</span>
                  <h2>登录系统</h2>
                  <p>使用研究账号或访问令牌进入科研工作区。</p>
                  <label>账号名称（可选）<input value={draftName} onChange={e => setDraftName(e.target.value)} placeholder="如：研究员" autoComplete="username" /></label>
                  <label>访问令牌<input type="password" autoComplete="off" value={draftToken} onChange={e => setDraftToken(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') login(); }} /></label>
                  <p className="form-error" role="alert">{connectionError}</p>
                  <div className="dialog-actions">
                    <button className="primary" disabled={!draftToken.trim() || connecting} onClick={login}>{connecting ? '正在验证…' : '登录'}</button>
                  </div>
                  <small className="caption">令牌仅保存在本页会话内存，刷新页面后需重新登录。</small>
                </>
              )}
            </div>
          </div>
        ) : (
          <div className="sources-content">
            <span className="eyebrow">DATA & SOURCES</span>
            <h2>数据与来源</h2>
            <p>历史统计来自 WHO COVID-19 周统计发布。数据反映报告时间，允许回溯修订；缺失值保留为空。</p>
            {sources?.error ? <p role="alert">数据服务暂不可用。</p> : sources?.start ? (
              <dl className="fact-list">
                <dt>覆盖时间</dt><dd>{sources.start} — {sources.end}</dd>
                <dt>国家与地区</dt><dd>{sources.countries.length}</dd>
                <dt>报告频率</dt><dd>每周报告；累计指标以报告周末为时点</dd>
              </dl>
            ) : <p role="status">正在读取数据范围…</p>}
            <p><a href="https://data.who.int/dashboards/covid19/data" target="_blank" rel="noreferrer">WHO 数据方法与使用条款 ↗</a></p>
            <div className="source-list">
              {sources?.source_status?.map((s: any) => (
                <div key={s.name} className="source-row">
                  <b>{s.name}</b>
                  <span>{s.last_success_at ? (s.metadata?.archive ? '归档最近核验/导入 ' : '最近成功处理 ') + new Date(s.last_success_at).toLocaleString('zh-CN') : '尚无成功同步'}{s.last_job?.status === 'failed' ? '；最近一次刷新失败，保留已有数据' : ''}</span>
                </div>
              ))}
            </div>
            <p className="caption">底图：Esri / Maxar / Earthstar Geographics。国家边界：Natural Earth，公共领域。官方事件与病例统计分开展示；事件按原文地理精度定位。</p>
          </div>
        )}
      </dialog>
    </div>
  );
}

createRoot(document.getElementById('root')!).render(
  <BrowserRouter><App /></BrowserRouter>
);

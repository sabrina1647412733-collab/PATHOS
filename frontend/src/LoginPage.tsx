import {useEffect,useState} from 'react';
import {useLocation,useNavigate} from 'react-router-dom';
import {Icon} from './Icon';
import {useConnection} from './state';

type AuthStatus = 'loading' | 'login' | 'bootstrap' | 'error';

export default function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const connection = useConnection();
  const [status, setStatus] = useState<AuthStatus>('loading');
  const [name, setName] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [remember, setRemember] = useState(true);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const from = (location.state as {from?: string} | null)?.from;
  const target = from && from !== '/login' ? from : '/studio';

  useEffect(() => {
    let cancelled = false;
    fetch('/api/auth/status')
      .then(response => { if (!response.ok) throw Error('登录服务暂不可用'); return response.json(); })
      .then(data => { if (!cancelled) setStatus(data.needs_bootstrap ? 'bootstrap' : 'login'); })
      .catch(() => { if (!cancelled) setStatus('error'); });
    return () => { cancelled = true; };
  }, []);

  async function submit() {
    const username = name.trim();
    if (status === 'bootstrap') {
      if (password.length < 8) { setError('密码至少 8 个字符'); return; }
      if (password !== confirm) { setError('两次输入的密码不一致'); return; }
    }
    if (!username || !password) { setError('请填写账号和密码'); return; }
    setBusy(true);
    setError('');
    try {
      const endpoint = status === 'bootstrap' ? '/api/auth/bootstrap' : '/api/auth/login';
      const body = status === 'bootstrap'
        ? {username, display_name: displayName.trim() || username, password}
        : {username, password};
      const response = await fetch(endpoint, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw Error(typeof data.detail === 'string' ? data.detail : '登录失败');
      connection.login(data.token, data.user?.display_name || data.user?.username || username, remember);
      setPassword('');
      setConfirm('');
      navigate(target, {replace: true});
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function logout() {
    connection.logout();
    setPassword('');
    setError('');
    setStatus('login');
  }

  return (
    <section className="login-page" aria-label="登录系统">
      <div className="login-page-shell">
        <div className="login-page-art">
          <span className="eyebrow">RESEARCH WORKSPACE</span>
          <h1>PATHOS<br /><span>研究系统</span></h1>
          <p>登录后可保存显微分析、科研回测与研究档案；所有记录都保留来源与时间。</p>
          <div className="login-page-art-meta">
            <span>Global Infectious Disease Observatory</span>
            <span>研究与教学用途 · 非临床诊断</span>
          </div>
        </div>
        <div className="login-page-panel">
          <button className="login-back quiet" onClick={() => navigate('/')}><Icon name="arrow" size={16}/> 返回首页</button>
          {connection.token ? (
            <>
              <span className="eyebrow">SIGNED IN</span>
              <h2>已登录</h2>
              <div className="login-identity"><span className="login-avatar"><Icon name="user" size={22}/></span><div><b>{connection.username || '研究员'}</b><small>研究服务已连接</small></div></div>
              <p className="caption">当前标签页登录状态会保留到关闭标签页；共享设备使用后请退出。</p>
              <div className="login-actions">
                <button onClick={logout}>退出登录</button>
                <button className="primary" onClick={() => navigate(target, {replace: true})}>继续使用</button>
              </div>
            </>
          ) : status === 'loading' ? (
            <p className="login-loading" role="status">正在连接登录服务…</p>
          ) : status === 'error' ? (
            <><h2>登录服务暂不可用</h2><p>请确认 API 服务和数据库已启动后重试。</p><button onClick={() => window.location.reload()}>重新加载</button></>
          ) : (
            <>
              <span className="eyebrow">{status === 'bootstrap' ? 'FIRST RUN' : 'LOGIN'}</span>
              <h2>{status === 'bootstrap' ? '创建管理员账号' : '登录系统'}</h2>
              <p>{status === 'bootstrap' ? '当前系统还没有账号。首次使用请创建管理员账号。' : '使用你的研究账号登录科研工作区。'}</p>
              <label>账号{status === 'bootstrap' ? '（管理员）' : ''}<input value={name} onChange={e => setName(e.target.value)} placeholder="如：researcher" autoComplete="username" /></label>
              {status === 'bootstrap' && <label>显示名称<input value={displayName} onChange={e => setDisplayName(e.target.value)} placeholder="如：研究员" autoComplete="name" /></label>}
              <label>密码<input type="password" autoComplete={status === 'bootstrap' ? 'new-password' : 'current-password'} value={password} onChange={e => setPassword(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && status === 'login') submit(); }} /></label>
              {status === 'bootstrap' && <label>确认密码<input type="password" autoComplete="new-password" value={confirm} onChange={e => setConfirm(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') submit(); }} /></label>}
              {status === 'login' && <label className="login-remember"><input type="checkbox" checked={remember} onChange={e => setRemember(e.target.checked)} />保持本次标签页登录（只存本标签页，关闭后清除）</label>}
              <p className="form-error" role="alert">{error}</p>
              <div className="login-actions">
                <button className="primary" disabled={busy} onClick={submit}>{busy ? '正在验证…' : status === 'bootstrap' ? '创建并登录' : '登录'}</button>
              </div>
              <small className="caption">{status === 'bootstrap' ? '密码至少 8 个字符；账号创建后即可直接使用。' : '账号密码仅用于本系统登录，不上传到外部服务。'}</small>
            </>
          )}
        </div>
      </div>
    </section>
  );
}

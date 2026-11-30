export function LoginPrompt({children = '登录后可使用科研工作区。'}: {children?: string}) {
  return (
    <div className="login-prompt">
      <p>{children}</p>
      <button className="primary" onClick={() => window.dispatchEvent(new Event('pathos:login'))}>登录系统</button>
    </div>
  );
}

import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { Button, Card } from "../components/ui";

export const LoginPage: React.FC = () => {
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState<"login" | "register" | "forgot">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [orgName, setOrgName] = useState("Acme SRE");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setMessage("");
    try {
      if (mode === "login") {
        await login(email, password);
        navigate("/");
      } else if (mode === "register") {
        await register(email, password, fullName, orgName);
        navigate("/");
      } else {
        setMessage("If an account exists for that email, reset instructions have been sent.");
      }
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Authentication failed");
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-slate-100 dark:bg-slate-950">
      <Card className="w-full max-w-md space-y-5">
        <div>
          <h1 className="text-xl font-bold">Autonomous Incident Copilot</h1>
          <p className="text-sm text-slate-500 mt-1">
            {mode === "login" && "Sign in to your organization workspace"}
            {mode === "register" && "Create a new enterprise account"}
            {mode === "forgot" && "Reset your account password"}
          </p>
        </div>

        {error && <div className="p-3 rounded-lg bg-rose-500/10 text-rose-500 text-sm">{error}</div>}
        {message && <div className="p-3 rounded-lg bg-emerald-500/10 text-emerald-500 text-sm">{message}</div>}

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === "register" && (
            <>
              <div>
                <label className="block text-xs font-medium mb-1">Full Name</label>
                <input
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Organization</label>
                <input
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
                  value={orgName}
                  onChange={(e) => setOrgName(e.target.value)}
                  required
                />
              </div>
            </>
          )}

          <div>
            <label className="block text-xs font-medium mb-1">Email</label>
            <input
              type="email"
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>

          {mode !== "forgot" && (
            <div>
              <label className="block text-xs font-medium mb-1">Password</label>
              <input
                type="password"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
          )}

          <Button type="submit" className="w-full">
            {mode === "login" ? "Sign In" : mode === "register" ? "Create Account" : "Send Reset Link"}
          </Button>
        </form>

        <div className="flex justify-between text-xs text-indigo-500">
          {mode !== "login" && (
            <button onClick={() => setMode("login")} className="hover:underline">
              Back to Sign In
            </button>
          )}
          {mode === "login" && (
            <>
              <button onClick={() => setMode("register")} className="hover:underline">
                Register account
              </button>
              <button onClick={() => setMode("forgot")} className="hover:underline">
                Forgot password?
              </button>
            </>
          )}
        </div>
      </Card>
    </div>
  );
};

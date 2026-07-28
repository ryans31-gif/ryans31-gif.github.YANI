import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { z } from "zod";

import { useAuth } from "@/features/auth/AuthProvider";
import { ApiError } from "@/shared/api/http-client";

const schema = z.object({
  email: z.email("Enter a valid email address"),
  password: z.string().min(1, "Enter your password"),
});
type LoginValues = z.infer<typeof schema>;

export function LoginPage() {
  const { login, session } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [submitError, setSubmitError] = useState<string | null>(null);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<LoginValues>({
    resolver: zodResolver(schema),
  });
  if (session) return <Navigate to="/" replace />;
  const destination = (location.state as { from?: string } | null)?.from ?? "/";
  const onSubmit = handleSubmit(async (values) => {
    setSubmitError(null);
    try {
      await login(values.email, values.password);
      void navigate(destination, { replace: true });
    } catch (error) {
      setSubmitError(error instanceof ApiError ? error.message : "Sign in failed. Please retry.");
    }
  });
  return (
    <main className="auth-page">
      <section className="auth-brand" aria-label="Yani AI introduction">
        <Link className="brand" to="/login"><span>Y</span> Yani AI</Link>
        <div>
          <p className="eyebrow">Engineering intelligence</p>
          <h1>Build with clarity.<br />Decide with confidence.</h1>
          <p>Professional AI collaboration for software and computer engineering teams.</p>
        </div>
        <p className="auth-brand__foot">Secure project context · Durable conversations · Provider independent</p>
      </section>
      <section className="auth-panel" aria-labelledby="login-title">
        <div className="auth-card">
          <p className="eyebrow">Welcome back</p>
          <h2 id="login-title">Sign in to your workspace</h2>
          <p className="muted">Continue your projects and engineering conversations.</p>
          {submitError && <div className="form-alert" role="alert">{submitError}</div>}
          <form className="form-stack" onSubmit={(event) => void onSubmit(event)} noValidate>
            <label>Email address<input type="email" autoComplete="email" {...register("email")} aria-invalid={Boolean(errors.email)} /></label>
            {errors.email && <p className="field-error">{errors.email.message}</p>}
            <label>Password<input type="password" autoComplete="current-password" {...register("password")} aria-invalid={Boolean(errors.password)} /></label>
            {errors.password && <p className="field-error">{errors.password.message}</p>}
            <button className="button button--primary button--wide" disabled={isSubmitting} type="submit">
              {isSubmitting ? "Signing in…" : "Sign in"}
            </button>
          </form>
          <p className="auth-switch">New to Yani? <Link to="/register">Create an account</Link></p>
        </div>
      </section>
    </main>
  );
}

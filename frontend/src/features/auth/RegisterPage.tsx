import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { z } from "zod";

import { useAuth } from "@/features/auth/AuthProvider";
import { ApiError } from "@/shared/api/http-client";

const schema = z.object({
  displayName: z.string().trim().min(2, "Enter your name").max(160),
  email: z.email("Enter a valid email address"),
  password: z.string().min(10, "Use at least 10 characters").max(256),
});
type RegisterValues = z.infer<typeof schema>;

export function RegisterPage() {
  const { register: createAccount, session } = useAuth();
  const navigate = useNavigate();
  const [submitError, setSubmitError] = useState<string | null>(null);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<RegisterValues>({ resolver: zodResolver(schema) });
  if (session) return <Navigate to="/" replace />;
  const onSubmit = handleSubmit(async (values) => {
    setSubmitError(null);
    try {
      await createAccount({ email: values.email, display_name: values.displayName, password: values.password });
      void navigate("/", { replace: true });
    } catch (error) {
      setSubmitError(error instanceof ApiError ? error.message : "Account creation failed.");
    }
  });
  return (
    <main className="auth-page">
      <section className="auth-brand" aria-label="Yani AI introduction">
        <Link className="brand" to="/register"><span>Y</span> Yani AI</Link>
        <div><p className="eyebrow">Start thoughtfully</p><h1>Your engineering workspace, ready when you are.</h1><p>Capture requirements, decisions, risks, and conversations in one focused place.</p></div>
        <p className="auth-brand__foot">No provider keys are stored in your browser.</p>
      </section>
      <section className="auth-panel" aria-labelledby="register-title">
        <div className="auth-card">
          <p className="eyebrow">Create workspace</p><h2 id="register-title">Create your account</h2><p className="muted">Use a development account for this milestone.</p>
          {submitError && <div className="form-alert" role="alert">{submitError}</div>}
          <form className="form-stack" onSubmit={(event) => void onSubmit(event)} noValidate>
            <label>Your name<input autoComplete="name" {...register("displayName")} /></label>{errors.displayName && <p className="field-error">{errors.displayName.message}</p>}
            <label>Email address<input type="email" autoComplete="email" {...register("email")} /></label>{errors.email && <p className="field-error">{errors.email.message}</p>}
            <label>Password<input type="password" autoComplete="new-password" {...register("password")} /></label>{errors.password && <p className="field-error">{errors.password.message}</p>}
            <button className="button button--primary button--wide" disabled={isSubmitting} type="submit">{isSubmitting ? "Creating account…" : "Create account"}</button>
          </form>
          <p className="auth-switch">Already have an account? <Link to="/login">Sign in</Link></p>
        </div>
      </section>
    </main>
  );
}

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import { z } from "zod";

import { projectApi } from "@/features/projects/api";
import { ApiError } from "@/shared/api/http-client";

const schema = z.object({
  name: z.string().trim().min(2, "Use at least 2 characters").max(200),
  description: z.string().trim().min(10, "Add a short project description").max(10_000),
  problemStatement: z.string().trim().min(10, "Describe the problem to solve").max(10_000),
  intendedUsers: z.string().trim().min(2, "Describe the intended users").max(5_000),
  technologyStack: z.string().trim().min(1, "Add at least one technology"),
  stage: z.enum(["discovery", "planning", "building", "testing", "maintenance"]),
  learningMode: z.boolean(),
});
type ProjectValues = z.infer<typeof schema>;

export function NewProjectPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { register, handleSubmit, formState: { errors } } = useForm<ProjectValues>({ resolver: zodResolver(schema), defaultValues: { stage: "planning", learningMode: false } });
  const create = useMutation({ mutationFn: projectApi.create, onSuccess: (project) => { void queryClient.invalidateQueries({ queryKey: ["projects"] }).then(() => navigate(`/projects/${project.id}`)); } });
  const onSubmit = handleSubmit((values) => create.mutate({
    name: values.name,
    description: values.description,
    problem_statement: values.problemStatement,
    intended_users: values.intendedUsers,
    requirements: values.problemStatement,
    technology_stack: values.technologyStack.split(",").map((value) => value.trim()).filter(Boolean),
    stage: values.stage,
    learning_mode: values.learningMode,
  }));
  return (
    <main className="page page--narrow">
      <nav className="breadcrumbs" aria-label="Breadcrumb"><Link to="/">Projects</Link><span>/</span><span>New project</span></nav>
      <header className="page-header"><div><p className="eyebrow">Project setup</p><h1>Shape the engineering brief</h1><p>Give Yani enough context to make useful, grounded recommendations.</p></div></header>
      {create.isError && <div className="form-alert" role="alert">{create.error instanceof ApiError ? create.error.message : "The project could not be created."}</div>}
      <form className="project-form" onSubmit={(event) => void onSubmit(event)} noValidate>
        <section className="form-section"><div><span>01</span><h2>Project identity</h2><p>A concise name and description keep conversations anchored.</p></div><div className="form-fields"><label>Project name<input {...register("name")} placeholder="Developer platform modernization" /></label>{errors.name && <p className="field-error">{errors.name.message}</p>}<label>Description<textarea rows={3} {...register("description")} placeholder="What are you building and why now?" /></label>{errors.description && <p className="field-error">{errors.description.message}</p>}</div></section>
        <section className="form-section"><div><span>02</span><h2>Problem and audience</h2><p>Describe the constraint before jumping to a solution.</p></div><div className="form-fields"><label>Problem statement<textarea rows={5} {...register("problemStatement")} placeholder="Teams currently struggle with…" /></label>{errors.problemStatement && <p className="field-error">{errors.problemStatement.message}</p>}<label>Intended users<textarea rows={3} {...register("intendedUsers")} placeholder="Platform engineers, application developers…" /></label>{errors.intendedUsers && <p className="field-error">{errors.intendedUsers.message}</p>}</div></section>
        <section className="form-section"><div><span>03</span><h2>Technical direction</h2><p>These are preferences, not irreversible decisions.</p></div><div className="form-fields"><label>Preferred technology stack<input {...register("technologyStack")} placeholder="Python, FastAPI, React, PostgreSQL" /></label><small>Separate technologies with commas.</small>{errors.technologyStack && <p className="field-error">{errors.technologyStack.message}</p>}<label>Current stage<select {...register("stage")}><option value="discovery">Discovery</option><option value="planning">Planning</option><option value="building">Building</option><option value="testing">Testing</option><option value="maintenance">Maintenance</option></select></label><label className="check-field"><input type="checkbox" {...register("learningMode")} /><span><b>Learning mode</b><small>Ask Yani to explain concepts while building.</small></span></label></div></section>
        <footer className="form-footer"><Link className="button button--ghost" to="/">Cancel</Link><button className="button button--primary" type="submit" disabled={create.isPending}>{create.isPending ? "Creating project…" : "Create project"}</button></footer>
      </form>
    </main>
  );
}

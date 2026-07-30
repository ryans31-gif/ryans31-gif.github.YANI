import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import { AppShell } from "@/app/AppShell";
import { ProtectedRoute } from "@/features/auth/ProtectedRoute";
import { LoadingState } from "@/shared/ui/AsyncState";

const NotFoundPage = lazy(() => import("@/app/NotFoundPage").then((module) => ({ default: module.NotFoundPage })));
const LoginPage = lazy(() => import("@/features/auth/LoginPage").then((module) => ({ default: module.LoginPage })));
const RegisterPage = lazy(() => import("@/features/auth/RegisterPage").then((module) => ({ default: module.RegisterPage })));
const EngineeringChatPage = lazy(() => import("@/features/chat/EngineeringChatPage").then((module) => ({ default: module.EngineeringChatPage })));
const ConversationHistoryPage = lazy(() => import("@/features/projects/ConversationHistoryPage").then((module) => ({ default: module.ConversationHistoryPage })));
const NewProjectPage = lazy(() => import("@/features/projects/NewProjectPage").then((module) => ({ default: module.NewProjectPage })));
const ProjectDashboardPage = lazy(() => import("@/features/projects/ProjectDashboardPage").then((module) => ({ default: module.ProjectDashboardPage })));
const ProjectOverviewPage = lazy(() => import("@/features/projects/ProjectOverviewPage").then((module) => ({ default: module.ProjectOverviewPage })));
const ApplicationSettingsPage = lazy(() => import("@/features/settings/ApplicationSettingsPage").then((module) => ({ default: module.ApplicationSettingsPage })));
const ModelSettingsPage = lazy(() => import("@/features/settings/ModelSettingsPage").then((module) => ({ default: module.ModelSettingsPage })));
const ExecutionPage = lazy(() => import("@/features/execution/ExecutionPage").then((module) => ({ default: module.ExecutionPage })));
const MemoryCenterPage = lazy(() => import("@/features/memory/MemoryCenterPage").then((module) => ({ default: module.MemoryCenterPage })));
const KnowledgeLibraryPage = lazy(() => import("@/features/memory/KnowledgeLibraryPage").then((module) => ({ default: module.KnowledgeLibraryPage })));
const AgentWorkspacePage = lazy(() => import("@/features/agents/AgentWorkspacePage").then((module) => ({ default: module.AgentWorkspacePage })));
const PluginCenterPage = lazy(() => import("@/features/plugins/PluginCenterPage").then((module) => ({ default: module.PluginCenterPage })));
const OperationsCenterPage = lazy(() => import("@/features/operations/OperationsCenterPage").then((module) => ({ default: module.OperationsCenterPage })));

export function AppRoutes() {
  return <Suspense fallback={<LoadingState label="Loading workspace" />}><Routes><Route path="/login" element={<LoginPage />} /><Route path="/register" element={<RegisterPage />} /><Route element={<ProtectedRoute />}><Route element={<AppShell />}><Route index element={<ProjectDashboardPage />} /><Route path="projects/new" element={<NewProjectPage />} /><Route path="projects/:projectId" element={<ProjectOverviewPage />} /><Route path="projects/:projectId/chat" element={<EngineeringChatPage />} /><Route path="projects/:projectId/chat/:conversationId" element={<EngineeringChatPage />} /><Route path="projects/:projectId/history" element={<ConversationHistoryPage />} /><Route path="projects/:projectId/memory" element={<MemoryCenterPage />} /><Route path="projects/:projectId/knowledge" element={<KnowledgeLibraryPage />} /><Route path="projects/:projectId/agents" element={<AgentWorkspacePage />} /><Route path="agents" element={<AgentWorkspacePage />} /><Route path="plugins" element={<PluginCenterPage />} /><Route path="execution" element={<ExecutionPage />} /><Route path="operations" element={<OperationsCenterPage />} /><Route path="memory" element={<Navigate to="/" replace />} /><Route path="settings/models" element={<ModelSettingsPage />} /><Route path="settings" element={<ApplicationSettingsPage />} /></Route></Route><Route path="/404" element={<NotFoundPage />} /><Route path="*" element={<Navigate to="/404" replace />} /></Routes></Suspense>;
}

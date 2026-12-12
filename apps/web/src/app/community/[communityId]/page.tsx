"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAppContext } from "@/components/Providers";
import { API_BASE, publicGet } from "@/lib/api";

interface CommunityDetail {
  id: string;
  entity_id: string;
  name_en: string;
  name_hi: string | null;
  community_type: string;
  description: string | null;
  member_count: number;
  post_count: number;
}

interface PostItem {
  id: string;
  post_type: string;
  title: string;
  body: string;
  author_name: string;
  comments_count: number;
  reactions_count: number;
  created_at: string;
}

interface PollItem {
  id: string;
  question: string;
  options: string[];
  vote_counts: number[];
  total_votes: number;
}

export default function CommunityPage() {
  const { communityId } = useParams<{ communityId: string }>();
  const { authToken } = useAppContext();
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [postType, setPostType] = useState("DISCUSSION");
  const [msg, setMsg] = useState("");

  const commQuery = useQuery({
    queryKey: ["community", communityId],
    queryFn: () => publicGet<CommunityDetail>(`/communities/${communityId}`),
  });
  const postsQuery = useQuery({
    queryKey: ["community-posts", communityId],
    queryFn: () => publicGet<PostItem[]>(`/communities/${communityId}/posts`),
  });
  const pollsQuery = useQuery({
    queryKey: ["community-polls", communityId],
    queryFn: () => publicGet<PollItem[]>(`/communities/${communityId}/polls`),
  });

  async function joinToggle() {
    if (!authToken) {
      setMsg("Please sign in on the Profile page to join.");
      return;
    }
    const r = await fetch(`${API_BASE}/communities/${communityId}/join`, {
      method: "POST",
      headers: { Authorization: `Bearer ${authToken}` },
    });
    if (r.ok) {
      commQuery.refetch();
      setMsg("Membership updated.");
    }
  }

  async function submitPost(e: React.FormEvent) {
    e.preventDefault();
    if (!authToken) {
      setMsg("Please sign in on the Profile page to post.");
      return;
    }
    const r = await fetch(`${API_BASE}/communities/${communityId}/posts`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${authToken}`,
      },
      body: JSON.stringify({ title, body, post_type: postType }),
    });
    if (r.ok) {
      setTitle("");
      setBody("");
      postsQuery.refetch();
      setMsg("Post published to Digital Chaupal.");
    } else {
      setMsg("Failed to post.");
    }
  }

  async function votePoll(pollId: string, optionIndex: number) {
    if (!authToken) {
      setMsg("Please sign in to vote.");
      return;
    }
    const r = await fetch(`${API_BASE}/polls/${pollId}/vote`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${authToken}`,
      },
      body: JSON.stringify({ option_index: optionIndex }),
    });
    if (r.ok) pollsQuery.refetch();
  }

  async function reactPost(postId: string) {
    if (!authToken) {
      setMsg("Please sign in to react.");
      return;
    }
    const r = await fetch(`${API_BASE}/posts/${postId}/reactions`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${authToken}`,
      },
      body: JSON.stringify({ reaction_type: "UPVOTE" }),
    });
    if (r.ok) postsQuery.refetch();
  }

  return (
    <div className="space-y-6">
      {commQuery.data && (
        <section className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <span className="rounded bg-[#0f2942] px-2 py-0.5 text-xs font-semibold text-white">
                {commQuery.data.community_type}
              </span>
              <h1 className="mt-2 text-2xl font-bold text-[#0f2942]">
                {commQuery.data.name_en}
                {commQuery.data.name_hi ? ` (${commQuery.data.name_hi})` : ""}
              </h1>
              <p className="mt-1 text-xs text-slate-600">
                Members: {commQuery.data.member_count} • Discussions: {commQuery.data.post_count}
              </p>
            </div>
            <div className="flex gap-2">
              <Link
                href={`/area/${commQuery.data.entity_id}`}
                className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold"
              >
                Area Dashboard
              </Link>
              <button
                onClick={joinToggle}
                className="rounded-lg bg-emerald-700 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-800"
              >
                Join / Leave Chaupal
              </button>
            </div>
          </div>
        </section>
      )}

      {msg && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
          {msg}
        </div>
      )}

      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <h2 className="text-base font-bold text-[#0f2942]">Start a Local Discussion</h2>
        <form onSubmit={submitPost} className="mt-3 space-y-3">
          <div className="flex flex-wrap gap-3">
            <select
              value={postType}
              onChange={(e) => setPostType(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="DISCUSSION">Discussion</option>
              <option value="QUESTION">Question</option>
            </select>
            <input
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Title..."
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <textarea
            required
            rows={3}
            value={body}
            onChange={(e) => setBody(e.target.value)}
            placeholder="Share constructive local civic questions or observations..."
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            className="rounded-lg bg-[#0f2942] px-4 py-2 text-sm font-semibold text-white"
          >
            Post
          </button>
        </form>
      </section>

      {pollsQuery.data && pollsQuery.data.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-base font-bold text-[#0f2942]">Community Polls</h2>
          {pollsQuery.data.map((pl) => (
            <div key={pl.id} className="rounded-lg border border-slate-200 bg-white p-4 space-y-2">
              <div className="font-semibold text-slate-900">{pl.question}</div>
              <div className="space-y-1.5">
                {pl.options.map((opt, idx) => (
                  <button
                    key={opt}
                    onClick={() => votePoll(pl.id, idx)}
                    className="flex w-full items-center justify-between rounded border border-slate-200 px-3 py-2 text-xs hover:bg-slate-50"
                  >
                    <span>{opt}</span>
                    <span className="font-semibold">{pl.vote_counts[idx] ?? 0} votes</span>
                  </button>
                ))}
              </div>
            </div>
          ))}
        </section>
      )}

      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold text-[#0f2942]">Community Threads</h2>
          <Link
            href={`/community/${communityId}/discussion`}
            className="text-xs font-semibold text-emerald-700 underline"
          >
            Discussion View →
          </Link>
        </div>
        {postsQuery.data?.map((p) => (
          <article key={p.id} className="rounded-lg border border-slate-200 bg-white p-4 space-y-2">
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <span className="rounded bg-slate-100 px-2 py-0.5 font-semibold text-slate-700">
                {p.post_type}
              </span>
              <span>By {p.author_name}</span>
            </div>
            <h3 className="font-semibold text-slate-900">{p.title}</h3>
            <p className="text-sm text-slate-700">{p.body}</p>
            <div className="flex items-center gap-4 text-xs text-slate-600 pt-1">
              <button onClick={() => reactPost(p.id)} className="font-semibold text-emerald-700">
                Support ({p.reactions_count})
              </button>
              <span>Comments: {p.comments_count}</span>
            </div>
          </article>
        ))}
      </section>
    </div>
  );
}

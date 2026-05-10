import json
from datetime import datetime

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


st.set_page_config(page_title="AI Prompt Analytics Dashboard", layout="wide")
st.title("AI Prompt Analytics Dashboard")
st.caption("Model selection → chat history JSON handoff → external NLP output JSON → visualizations")


def build_gauge(value: float, title: str, axis_min: float, axis_max: float) -> go.Figure:
	fig = go.Figure(
		go.Indicator(
			mode="gauge+number",
			value=value,
			title={"text": title},
			gauge={
				"axis": {"range": [axis_min, axis_max]},
				"bar": {"color": "#1f77b4"},
			},
		)
	)
	fig.update_layout(height=220, margin=dict(l=15, r=15, t=40, b=15))
	return fig


def clamp(value: float, low: float, high: float) -> float:
	return max(low, min(high, value))


def safe_timestamp(raw_value, fallback_index: int) -> str:
	if raw_value:
		parsed = pd.to_datetime(raw_value, errors="coerce")
		if pd.notna(parsed):
			return parsed.isoformat()
	fallback = datetime.utcnow() + pd.to_timedelta(fallback_index, unit="m")
	return fallback.isoformat()


def extract_messages(model_name: str, raw_history: str) -> list[dict]:
	parsed = json.loads(raw_history)
	if isinstance(parsed, dict):
		if "messages" in parsed and isinstance(parsed["messages"], list):
			parsed = parsed["messages"]
		elif "chat_history" in parsed and isinstance(parsed["chat_history"], list):
			parsed = parsed["chat_history"]
		else:
			raise ValueError("JSON object must contain a list under 'messages' or 'chat_history'.")

	if not isinstance(parsed, list):
		raise ValueError("Chat history JSON must be a list or an object containing a message list.")

	messages = []
	for idx, item in enumerate(parsed):
		if not isinstance(item, dict):
			continue

		if model_name == "ChatGPT":
			role = str(item.get("role", "")).lower()
			content = item.get("content") or item.get("text") or ""
			timestamp = item.get("timestamp") or item.get("created_at")
		elif model_name == "Claude":
			role = str(item.get("role") or item.get("speaker") or "").lower()
			content = item.get("content") or item.get("text") or item.get("message") or ""
			timestamp = item.get("timestamp") or item.get("time")
		elif model_name == "Gemini":
			role = str(item.get("role") or item.get("author") or "").lower()
			parts = item.get("parts")
			if isinstance(parts, list):
				content = " ".join(str(part.get("text", "")) if isinstance(part, dict) else str(part) for part in parts)
			else:
				content = item.get("content") or item.get("text") or ""
			timestamp = item.get("timestamp") or item.get("time")
		else:
			raise ValueError("Unsupported model selected.")

		if role in {"user", "human", "prompt"} and str(content).strip():
			messages.append(
				{
					"content": str(content).strip(),
					"timestamp": safe_timestamp(timestamp, idx),
				}
			)

	if not messages:
		raise ValueError("No user prompts found in chat history for the selected model.")
	return messages

def parse_prompt_data(raw_json: str) -> pd.DataFrame:
	parsed = json.loads(raw_json)
	if not isinstance(parsed, list):
		raise ValueError("Generated analytics JSON must be a list of objects.")

	required_columns = {
		"Prompt",
		"sentiment_score",
		"reprompt_count",
		"productivity_score",
		"timestamp",
		"used_topic",
		"prompt_IQ",
	}

	df = pd.DataFrame(parsed)
	missing = required_columns.difference(df.columns)
	if missing:
		missing_str = ", ".join(sorted(missing))
		raise ValueError(f"Missing required fields: {missing_str}")

	df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
	if df["timestamp"].isna().any():
		raise ValueError("One or more 'timestamp' values are invalid.")

	numeric_cols = ["sentiment_score", "reprompt_count", "productivity_score", "prompt_IQ"]
	for col in numeric_cols:
		df[col] = pd.to_numeric(df[col], errors="coerce")
		if df[col].isna().any():
			raise ValueError(f"One or more '{col}' values are invalid.")

	df["sentiment_score"] = df["sentiment_score"].clip(0, 1)
	df["productivity_score"] = df["productivity_score"].clip(0, 1)
	df["prompt_IQ"] = df["prompt_IQ"].clip(0, 100)

	return df.sort_values("timestamp").reset_index(drop=True)


with open("C:\\Programs\\NLP\\Project1\\data.json", "r", encoding="utf-8") as data_file:
	default_output_json = data_file.read()

default_chat_history = json.dumps(
	[
		{
			"role": "user",
			"content": "Analyze the sentiment of this restaurant review and classify it.",
			"timestamp": "2026-02-15T10:12:33Z",
		},
		{
			"role": "assistant",
			"content": "Sure, please share the review text.",
			"timestamp": "2026-02-15T10:12:40Z",
		},
		{
			"role": "user",
			"content": "Summarize the key themes and predict star rating from this review.",
			"timestamp": "2026-02-15T10:18:02Z",
		},
	],
	indent=2,
)

tab1, tab2, tab3 = st.tabs([
	"1) AI Model Selection",
	"2) Chat History Input + External Output",
	"3) Insights & Visualizations",
])

with tab1:
	st.subheader("Choose your AI chat model")
	selected_model = st.selectbox("Model", ["Claude", "ChatGPT", "Gemini"], index=1)
	st.session_state["selected_model"] = selected_model
	st.success(f"Selected model: {selected_model}")

with tab2:
	st.subheader("Paste chat history JSON")
	st.write("This frontend extracts user prompts by selected model format and prepares data for your external NLP service.")

	chat_history_json = st.text_area(
		"Chat history JSON",
		value=st.session_state.get("chat_history_json", default_chat_history),
		height=300,
	)
	st.session_state["chat_history_json"] = chat_history_json

	if st.button("Interpret Chat History", type="primary"):
		try:
			messages = extract_messages(st.session_state.get("selected_model", "ChatGPT"), chat_history_json)
			st.session_state["extracted_messages"] = messages
			st.success("Chat history interpreted successfully. Send these prompts to your NLP model pipeline.")
		except Exception as error:
			st.error(f"Unable to process chat history: {error}")

	extracted_messages = st.session_state.get("extracted_messages", [])
	if extracted_messages:
		st.markdown("### Extracted user prompts payload")
		st.json(extracted_messages)

	model_output_json = st.text_area(
		"Paste external NLP output JSON (must match data.json format)",
		value=st.session_state.get("model_output_json", default_output_json),
		height=260,
	)
	st.session_state["model_output_json"] = model_output_json

with tab3:
	st.subheader("Key indicators dashboard")
	active_model = st.session_state.get("selected_model", "ChatGPT")
	st.write(f"Active model: **{active_model}**")

	raw_json = st.session_state.get("model_output_json", default_output_json)
	try:
		df = parse_prompt_data(raw_json)
	except Exception as error:
		st.error(f"Unable to parse external NLP output JSON: {error}")
		st.stop()

	avg_sentiment = df["sentiment_score"].mean()
	avg_productivity = df["productivity_score"].mean()
	avg_iq = df["prompt_IQ"].mean()
	avg_reprompts = df["reprompt_count"].mean()
	reprompt_max = max(float(df["reprompt_count"].max()), 1.0)
	normalized_reprompts = min(avg_reprompts / reprompt_max, 1.0)

	kpi_col1, kpi_col2, kpi_col3, kpi_col4 = st.columns(4)
	with kpi_col1:
		st.plotly_chart(build_gauge(avg_sentiment, "Avg Sentiment (0-1)", 0, 1), use_container_width=True)
	with kpi_col2:
		st.plotly_chart(build_gauge(avg_productivity, "Avg Productivity (0-1)", 0, 1), use_container_width=True)
	with kpi_col3:
		st.plotly_chart(build_gauge(avg_iq, "Avg Prompt IQ (0-100)", 0, 100), use_container_width=True)
	with kpi_col4:
		st.plotly_chart(
			build_gauge(normalized_reprompts, f"Avg Reprompts ({avg_reprompts:.2f})", 0, 1),
			use_container_width=True,
		)

	st.markdown("### Topic & distribution charts")
	topic_counts = (
		df["used_topic"]
		.value_counts(dropna=False)
		.rename_axis("used_topic")
		.reset_index(name="count")
	)
	fig_topics = px.bar(
		topic_counts,
		x="used_topic",
		y="count",
		title="Prompts per Topic",
		labels={"used_topic": "Topic", "count": "Prompt Count"},
	)
	st.plotly_chart(fig_topics, use_container_width=True)

	metric_df = pd.DataFrame(
		{
			"metric": ["sentiment_score", "productivity_score", "reprompt_count"],
			"average": [avg_sentiment, avg_productivity, avg_reprompts],
		}
	)
	fig_averages = px.bar(
		metric_df,
		x="metric",
		y="average",
		title="Average Metrics (Excluding IQ)",
		labels={"metric": "Metric", "average": "Average Value"},
	)
	st.plotly_chart(fig_averages, use_container_width=True)

	iq_bar_df = pd.DataFrame({"metric": ["prompt_IQ"], "average": [avg_iq]})
	fig_iq_average = px.bar(
		iq_bar_df,
		x="metric",
		y="average",
		title="Average Prompt IQ (0-100)",
		labels={"metric": "Metric", "average": "Average IQ"},
		range_y=[0, 100],
	)
	st.plotly_chart(fig_iq_average, use_container_width=True)

	st.markdown("### Timeline (Excluding IQ)")
	timeline_df = df[["timestamp", "sentiment_score", "productivity_score", "reprompt_count"]]
	timeline_long = timeline_df.melt(id_vars="timestamp", var_name="metric", value_name="value")
	fig_timeline = px.line(
		timeline_long,
		x="timestamp",
		y="value",
		color="metric",
		markers=True,
		title="Metric Trends Over Time",
		labels={"timestamp": "Time", "value": "Value", "metric": "Metric"},
	)
	st.plotly_chart(fig_timeline, use_container_width=True)

	st.markdown("### IQ Timeline (0-100)")
	fig_iq_timeline = px.line(
		df,
		x="timestamp",
		y="prompt_IQ",
		markers=True,
		title="Prompt IQ Trend Over Time",
		labels={"timestamp": "Time", "prompt_IQ": "Prompt IQ"},
		range_y=[0, 100],
	)
	st.plotly_chart(fig_iq_timeline, use_container_width=True)

	st.markdown("### External model data preview")
	st.dataframe(df, use_container_width=True)

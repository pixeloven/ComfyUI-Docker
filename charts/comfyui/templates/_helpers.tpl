{{- define "comfyui.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "comfyui.fullname" -}}
{{- if .Values.fullnameOverride -}}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- $name := default .Chart.Name .Values.nameOverride -}}
{{- if contains $name .Release.Name -}}
{{- .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}
{{- end -}}

{{- define "comfyui.selectorLabels" -}}
app.kubernetes.io/name: {{ include "comfyui.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{- define "comfyui.labels" -}}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" }}
{{ include "comfyui.selectorLabels" . }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end -}}

{{/* repository:tag[@digest], from an image block and the tag to use when it sets none. */}}
{{- define "comfyui.image" -}}
{{- $tag := .image.tag | default .defaultTag -}}
{{- if .image.digest -}}
{{- printf "%s:%s@%s" .image.repository $tag .image.digest -}}
{{- else -}}
{{- printf "%s:%s" .image.repository $tag -}}
{{- end -}}
{{- end -}}

{{/*
The seven volume roots: values key, volume name, mount path and claim suffix.
*/}}
{{- define "comfyui.volumeRoots" -}}
models: {name: models, mountPath: /app/models, suffix: models}
customNodes: {name: custom-nodes, mountPath: /app/custom_nodes, suffix: custom-nodes}
datasets: {name: datasets, mountPath: /app/datasets, suffix: datasets}
input: {name: input, mountPath: /app/input, suffix: input}
output: {name: output, mountPath: /app/output, suffix: output}
temp: {name: temp, mountPath: /app/temp, suffix: temp}
user: {name: user, mountPath: /app/user, suffix: user}
{{- end -}}

{{- define "comfyui.claimName" -}}
{{- if .persistence.existingClaim -}}
{{- .persistence.existingClaim -}}
{{- else -}}
{{- printf "%s-%s" .fullname .suffix -}}
{{- end -}}
{{- end -}}

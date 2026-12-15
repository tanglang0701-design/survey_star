<template>
  <div class="rt-editor">
    <Toolbar class="rt-toolbar" :editor="editorRef" :defaultConfig="toolbarConfig" mode="simple" />
    <Editor
      class="rt-body"
      v-model="valueHtml"
      :defaultConfig="editorConfig"
      mode="simple"
      @onCreated="handleCreated"
      @onChange="handleChange"
    />
  </div>
</template>

<script setup lang="ts">
import '@wangeditor/editor/dist/css/style.css'
import { onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import { Editor, Toolbar } from '@wangeditor/editor-for-vue'
import type { IDomEditor, IEditorConfig, IToolbarConfig } from '@wangeditor/editor'

const props = withDefaults(
  defineProps<{
    modelValue: string
    placeholder?: string
    height?: number
  }>(),
  { placeholder: '请输入内容…', height: 200 },
)

const emit = defineEmits<{ (e: 'update:modelValue', v: string): void }>()

const editorRef = shallowRef<IDomEditor>()
const valueHtml = ref(props.modelValue || '')

watch(
  () => props.modelValue,
  (v) => {
    if ((v || '') !== valueHtml.value) valueHtml.value = v || ''
  },
)

const toolbarConfig: Partial<IToolbarConfig> = {
  toolbarKeys: [
    'headerSelect',
    'bold',
    'italic',
    'underline',
    'color',
    'bgColor',
    '|',
    'bulletedList',
    'numberedList',
    'blockquote',
    'justifyLeft',
    'justifyCenter',
    'justifyRight',
    '|',
    'insertLink',
    'undo',
    'redo',
  ],
}

const editorConfig: Partial<IEditorConfig> = {
  placeholder: props.placeholder,
}

function handleCreated(editor: IDomEditor) {
  editorRef.value = editor
}

function handleChange(editor: IDomEditor) {
  const html = editor.getHtml()
  if (html !== props.modelValue) emit('update:modelValue', html)
}

onBeforeUnmount(() => {
  const editor = editorRef.value
  if (editor) editor.destroy()
})
</script>

<style scoped>
.rt-editor {
  border: 1px solid #dcdfe6;
  border-radius: 9px;
  overflow: hidden;
  width: 100%;
  background: #fff;
}
.rt-toolbar {
  border-bottom: 1px solid #e6e8f0;
}
.rt-body {
  height: 200px !important;
  overflow-y: hidden;
}
</style>

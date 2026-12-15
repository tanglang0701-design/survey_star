<template>
  <div class="design-page">
    <div v-if="loading" class="loading-wrap">
      <el-skeleton :rows="8" animated />
    </div>
    <template v-else-if="survey">
      <!-- 顶部操作栏 -->
      <div class="design-top card">
        <div class="top-left">
          <el-button text circle class="back-btn" title="返回我的问卷" @click="goBack">
            <el-icon :size="18"><ArrowLeft /></el-icon>
          </el-button>
          <el-input v-model="title" class="title-input" placeholder="请输入问卷标题" maxlength="200" />
          <el-tag :type="(STATUS_TAG_TYPES[survey.status] as any)" effect="light" round>
            {{ STATUS_LABELS[survey.status] }}
          </el-tag>
          <el-tag type="info" effect="plain" round>{{ SURVEY_TYPE_LABELS[survey.type] }}</el-tag>
        </div>
        <div class="top-actions">
          <el-button v-if="survey.type !== 'webpage'" @click="openSettings">
            <el-icon><Setting /></el-icon><span class="btn-text">设置</span>
          </el-button>
          <el-button @click="openPreview">
            <el-icon><View /></el-icon><span class="btn-text">预览</span>
          </el-button>
          <el-button v-if="survey.status === 'published'" @click="shareVisible = true">
            <el-icon><Share /></el-icon><span class="btn-text">分享</span>
          </el-button>
          <el-button type="primary" plain :loading="saving" :disabled="publishing" @click="saveAll(false)">
            <el-icon><Check /></el-icon><span class="btn-text">保存</span>
          </el-button>
          <el-button
            v-if="survey.status !== 'published'"
            type="primary"
            :loading="publishing"
            :disabled="saving"
            @click="publishNow"
          >
            {{ survey.status === 'closed' ? '重新发布' : '发布' }}
          </el-button>
          <el-button v-else type="warning" plain :loading="publishing" :disabled="saving" @click="closeNow">
            关闭
          </el-button>
        </div>
      </div>

      <el-alert
        v-if="hasResponses"
        class="resp-alert"
        type="info"
        show-icon
        :closable="false"
        title="已有答卷，部分修改受限"
        description="已有答卷后：题目/选项只能隐藏不能删除，不能修改题型；新增题目仅对新答卷生效；修改考试分值/答案/及格线会自动重算历史成绩。"
      />

      <div v-if="survey.type !== 'webpage'" class="design-grid">
        <!-- 左侧题型面板 -->
        <aside class="palette card">
          <div class="panel-title">添加内容</div>
          <div v-for="g in paletteGroups" :key="g.group" class="palette-group">
            <div class="palette-group-name">{{ g.group }}</div>
            <div class="palette-items">
              <button v-for="it in g.items" :key="it.type" type="button" class="palette-btn" @click="addQuestion(it.type)">
                <el-icon><Plus /></el-icon>{{ it.label }}
              </button>
            </div>
          </div>
        </aside>

        <!-- 中间题目画布 -->
        <section class="canvas">
          <div class="canvas-head flex-between">
            <div>
              <h2 class="canvas-title">{{ title || '未命名' }}</h2>
              <div class="muted canvas-sub">
                共 {{ answerableCount }} 道题
                <template v-if="survey.type === 'exam'"> · 总分 {{ fmtScore(totalScore) }} 分</template>
                <template v-if="hasResponses"> · 已有 {{ survey.response_count }} 份答卷</template>
              </div>
            </div>
            <el-button text type="primary" @click="activeKey = null">编辑问卷信息</el-button>
          </div>

          <draggable
            v-if="questions.length"
            v-model="questions"
            item-key="_key"
            handle=".drag-handle"
            :animation="180"
            ghost-class="q-ghost"
            class="q-list"
          >
            <template #item="{ element, index }">
              <div
                class="q-card card"
                :class="{
                  active: element._key === activeKey,
                  'is-hidden': element.is_hidden,
                  'is-divider': element.type === 'page_break' || element.type === 'divider',
                }"
                @click="selectQuestion(element._key!)"
              >
                <div class="drag-handle" title="拖拽排序" @click.stop>
                  <el-icon><Rank /></el-icon>
                </div>
                <div class="q-card-main">
                  <div class="q-card-head">
                    <span class="q-type-tag">{{ cardTypeLabel(element, index) }}</span>
                    <el-tag v-if="element.required && !NON_ANSWERABLE_TYPES.has(element.type)" size="small" type="danger" effect="plain">必答</el-tag>
                    <el-tag v-if="element.is_hidden" size="small" type="info">已隐藏</el-tag>
                    <el-tag v-if="survey.type === 'exam' && element.score > 0" size="small" type="warning" effect="plain">
                      {{ fmtScore(element.score) }} 分
                    </el-tag>
                  </div>
                  <div class="q-card-title">{{ cardTitle(element) }}</div>
                  <div v-if="hasInlineOptions(element.type)" class="q-card-opts">
                    <span v-for="o in visibleOpts(element)" :key="o.id" class="mini-opt">{{ o.label || '（空）' }}</span>
                  </div>
                </div>
                <div class="q-card-actions" @click.stop>
                  <el-tooltip content="复制" placement="top">
                    <el-button text size="small" @click="duplicateQuestion(index)">
                      <el-icon><CopyDocument /></el-icon>
                    </el-button>
                  </el-tooltip>
                  <el-tooltip :content="element.is_hidden ? '恢复显示' : '隐藏'" placement="top">
                    <el-button text size="small" @click="element.is_hidden = !element.is_hidden">
                      <el-icon><component :is="element.is_hidden ? 'View' : 'Hide'" /></el-icon>
                    </el-button>
                  </el-tooltip>
                  <el-tooltip :content="hasResponses ? '已有答卷，只能隐藏不能删除' : '删除'" placement="top">
                    <span>
                      <el-button text size="small" :disabled="hasResponses" @click="removeQuestion(index)">
                        <el-icon><Delete /></el-icon>
                      </el-button>
                    </span>
                  </el-tooltip>
                </div>
              </div>
            </template>
          </draggable>

          <div v-else class="empty-canvas card">
            <div class="empty-emoji">📝</div>
            <div class="empty-title">还没有内容</div>
            <div class="muted">从左侧选择题型或区块开始创建{{ SURVEY_TYPE_LABELS[survey.type] }}</div>
          </div>
        </section>

        <!-- 右侧属性面板 -->
        <aside class="props card">
          <template v-if="activeQuestion">
            <div class="panel-title flex-between">
              <span>{{ TYPE_LABELS[activeQuestion.type] }}{{ activeIndex >= 0 ? ' · 属性' : '' }}</span>
              <el-switch
                v-model="activeQuestion.is_hidden"
                inline-prompt
                active-text="隐藏"
                inactive-text="显示"
                style="--el-switch-on-color: #909399"
              />
            </div>

            <template v-if="activeQuestion.type === 'page_break'">
              <p class="muted hint-block">分页组件会把后续题目放到下一页展示。可拖拽调整位置，隐藏后该分页失效，页面自动合并。</p>
            </template>
            <template v-else-if="activeQuestion.type === 'divider'">
              <p class="muted hint-block">分割线区块用于在展示页中分隔内容。</p>
            </template>
            <template v-else>
              <!-- 题干 / 内容 -->
              <div class="field">
                <label class="field-label">
                  {{ contentLabel(activeQuestion.type) }}
                  <span v-if="activeQuestion.type !== 'paragraph' && activeQuestion.type !== 'richtext' && activeQuestion.type !== 'image' && activeQuestion.type !== 'button'" class="req-mark">*</span>
                </label>
                <template v-if="activeQuestion.type === 'paragraph' || activeQuestion.type === 'richtext'">
                  <RichTextEditor v-model="activeQuestion.title" :height="180" />
                </template>
                <el-input
                  v-else-if="activeQuestion.type === 'image'"
                  v-model="activeQuestion.title"
                  placeholder="图片说明（可选）"
                />
                <el-input
                  v-else-if="activeQuestion.type === 'heading'"
                  v-model="activeQuestion.title"
                  placeholder="请输入标题"
                  maxlength="100"
                />
                <el-input
                  v-else
                  v-model="activeQuestion.title"
                  type="textarea"
                  :autosize="{ minRows: 2, maxRows: 5 }"
                  :placeholder="activeQuestion.type === 'button' ? '按钮文字' : '请输入题干'"
                  maxlength="500"
                />
              </div>

              <!-- 题目说明 -->
              <div v-if="isAnswerable(activeQuestion.type)" class="field">
                <label class="field-label">题目说明（可选）</label>
                <el-input v-model="activeQuestion.description" type="textarea" :rows="2" placeholder="帮助填写者理解题目" />
              </div>

              <!-- 必答 -->
              <div v-if="isAnswerable(activeQuestion.type)" class="field field-inline">
                <el-switch v-model="activeQuestion.required" />
                <span>设为必答题</span>
              </div>

              <!-- ========== 各题型配置 ========== -->
              <!-- 选择类：单选/多选/下拉/排序 -->
              <template v-if="['single_choice', 'multi_choice', 'dropdown', 'ranking'].includes(activeQuestion.type)">
                <div class="field">
                  <label class="field-label">选项</label>
                  <ItemsEditor
                    v-model="aq.config.options"
                    label-prefix="选项"
                    id-prefix="o"
                    :locked-ids="survey.used_ids"
                    :min-items="1"
                  />
                </div>
                <template v-if="survey.type === 'exam' && (activeQuestion.type === 'single_choice' || activeQuestion.type === 'multi_choice')">
                  <div class="field">
                    <label class="field-label">正确答案 <span class="req-mark">*</span></label>
                    <el-radio-group
                      v-if="activeQuestion.type === 'single_choice'"
                      :model-value="correctSingle()"
                      class="correct-list"
                      @update:model-value="setCorrect"
                    >
                      <el-radio v-for="o in visibleItems(aq.config.options)" :key="o.id" :value="o.id">
                        {{ o.label || '（未命名选项）' }}
                      </el-radio>
                    </el-radio-group>
                    <el-checkbox-group
                      v-else
                      :model-value="correctMulti()"
                      class="correct-list"
                      @update:model-value="setCorrect"
                    >
                      <el-checkbox v-for="o in visibleItems(aq.config.options)" :key="o.id" :value="o.id">
                        {{ o.label || '（未命名选项）' }}
                      </el-checkbox>
                    </el-checkbox-group>
                  </div>
                  <div class="field">
                    <label class="field-label">分值</label>
                    <el-input-number v-model="aq.score" :min="0" :max="1000" :step="1" controls-position="right" style="width: 140px" />
                  </div>
                  <div class="field">
                    <label class="field-label">答案解析（可选）</label>
                    <el-input v-model="aq.analysis" type="textarea" :rows="2" placeholder="提交后展示给考生" />
                  </div>
                </template>
              </template>

              <!-- 判断题 -->
              <template v-else-if="activeQuestion.type === 'true_false'">
                <div class="field">
                  <label class="field-label">选项文案</label>
                  <ItemsEditor
                    v-model="aq.config.options"
                    label-prefix="选项"
                    id-prefix="tf"
                    :locked-ids="survey.used_ids"
                    :allow-hide="false"
                    :min-items="2"
                  />
                </div>
                <div class="field">
                  <label class="field-label">正确答案 <span class="req-mark">*</span></label>
                  <el-radio-group :model-value="correctSingle()" class="correct-list" @update:model-value="setCorrect">
                    <el-radio v-for="o in visibleItems(aq.config.options)" :key="o.id" :value="o.id">{{ o.label }}</el-radio>
                  </el-radio-group>
                </div>
                <div class="field">
                  <label class="field-label">分值</label>
                  <el-input-number v-model="aq.score" :min="0" :max="1000" :step="1" controls-position="right" style="width: 140px" />
                </div>
                <div class="field">
                  <label class="field-label">答案解析（可选）</label>
                  <el-input v-model="aq.analysis" type="textarea" :rows="2" placeholder="提交后展示给考生" />
                </div>
              </template>

              <!-- 填空题 -->
              <template v-else-if="activeQuestion.type === 'fill_blank'">
                <template v-if="survey.type === 'exam'">
                  <div class="field">
                    <label class="field-label">填空设置</label>
                    <div class="blank-list">
                      <div v-for="(b, bi) in aq.config.blanks" :key="b.id" class="sub-card">
                        <div class="flex-between">
                          <span class="sub-card-title">第 {{ bi + 1 }} 空</span>
                          <el-button text size="small" :disabled="aq.config.blanks.length <= 1" @click="removeBlank(bi)">
                            <el-icon><Delete /></el-icon>
                          </el-button>
                        </div>
                        <div class="field">
                          <label class="field-label">输入框提示</label>
                          <el-input v-model="b.placeholder" size="small" placeholder="如：请输入城市名" />
                        </div>
                        <div class="field">
                          <label class="field-label">标准答案 <span class="req-mark">*</span></label>
                          <el-input v-model="b.answer" size="small" placeholder="标准答案" />
                        </div>
                        <div class="field">
                          <label class="field-label">匹配规则</label>
                          <div class="flex gap-8">
                            <el-select v-model="b.match" size="small" style="flex: 1">
                              <el-option value="exact" label="精确匹配" />
                              <el-option value="contains" label="包含匹配" />
                            </el-select>
                            <el-input-number
                              v-model="b.score"
                              size="small"
                              :min="0"
                              :max="1000"
                              controls-position="right"
                              style="width: 110px"
                              @change="syncBlankScores"
                            />
                          </div>
                          <div class="muted small-tip">右侧为该空分值</div>
                        </div>
                        <el-checkbox v-model="b.ignore_case" size="small">忽略大小写</el-checkbox>
                      </div>
                    </div>
                    <el-button size="small" plain class="add-blank-btn" @click="addBlank">
                      <el-icon><Plus /></el-icon>添加填空
                    </el-button>
                    <div class="muted small-tip">题目分值 = 各空分值之和：{{ fmtScore(blanksTotal) }} 分</div>
                  </div>
                  <div class="field">
                    <label class="field-label">答案解析（可选）</label>
                    <el-input v-model="aq.analysis" type="textarea" :rows="2" placeholder="提交后展示给考生" />
                  </div>
                </template>
                <template v-else>
                  <div class="field">
                    <label class="field-label">输入框提示</label>
                    <el-input v-model="aq.config.placeholder" placeholder="如：请输入您的姓名" />
                  </div>
                  <div class="field">
                    <label class="field-label">最大长度</label>
                    <el-input-number v-model="aq.config.max_length" :min="1" :max="5000" controls-position="right" style="width: 160px" />
                  </div>
                </template>
              </template>

              <!-- 多行文本 / 简答 -->
              <!-- 单行文本（考试基础信息，不计分） -->
              <template v-else-if="activeQuestion.type === 'text_input'">
                <div class="field">
                  <label class="field-label">输入框提示</label>
                  <el-input v-model="aq.config.placeholder" placeholder="如：请输入您的姓名" />
                </div>
                <div class="field">
                  <label class="field-label">最大长度</label>
                  <el-input-number v-model="aq.config.max_length" :min="1" :max="2000" controls-position="right" style="width: 160px" />
                </div>
              </template>

              <!-- 多行文本 / 简答 -->
              <template v-else-if="activeQuestion.type === 'textarea' || activeQuestion.type === 'essay'">
                <div class="field">
                  <label class="field-label">输入框提示</label>
                  <el-input v-model="aq.config.placeholder" placeholder="请输入提示文字" />
                </div>
                <div class="field">
                  <label class="field-label">最大长度</label>
                  <el-input-number v-model="aq.config.max_length" :min="1" :max="10000" controls-position="right" style="width: 160px" />
                </div>
                <template v-if="activeQuestion.type === 'essay'">
                  <div class="field">
                    <label class="field-label">满分分值 <span class="req-mark">*</span></label>
                    <el-input-number v-model="aq.score" :min="0" :max="1000" :step="1" controls-position="right" style="width: 140px" />
                  </div>
                  <div class="field">
                    <label class="field-label">参考答案 / 评分要点（可选）</label>
                    <el-input v-model="aq.analysis" type="textarea" :rows="2" placeholder="阅卷参考，提交后按设置展示给考生" />
                  </div>
                </template>
              </template>

              <!-- NPS -->
              <template v-else-if="activeQuestion.type === 'nps'">
                <div class="field">
                  <label class="field-label">量表左端文案（0 分）</label>
                  <el-input v-model="aq.config.min_label" />
                </div>
                <div class="field">
                  <label class="field-label">量表右端文案（10 分）</label>
                  <el-input v-model="aq.config.max_label" />
                </div>
              </template>

              <!-- 日期时间 -->
              <template v-else-if="activeQuestion.type === 'datetime'">
                <div class="field">
                  <label class="field-label">类型</label>
                  <el-radio-group v-model="aq.config.mode">
                    <el-radio-button value="date">日期</el-radio-button>
                    <el-radio-button value="time">时间</el-radio-button>
                    <el-radio-button value="datetime">日期时间</el-radio-button>
                  </el-radio-group>
                </div>
                <div class="field">
                  <label class="field-label">最早可选（可选）</label>
                  <el-date-picker v-if="aq.config.mode === 'date'" v-model="aq.config.min" type="date" value-format="YYYY-MM-DD" placeholder="不限" style="width: 100%" />
                  <el-date-picker v-else-if="aq.config.mode === 'datetime'" v-model="aq.config.min" type="datetime" value-format="YYYY-MM-DDTHH:mm" placeholder="不限" style="width: 100%" />
                  <el-time-picker v-else v-model="aq.config.min" value-format="HH:mm" placeholder="不限" style="width: 100%" />
                </div>
                <div class="field">
                  <label class="field-label">最晚可选（可选）</label>
                  <el-date-picker v-if="aq.config.mode === 'date'" v-model="aq.config.max" type="date" value-format="YYYY-MM-DD" placeholder="不限" style="width: 100%" />
                  <el-date-picker v-else-if="aq.config.mode === 'datetime'" v-model="aq.config.max" type="datetime" value-format="YYYY-MM-DDTHH:mm" placeholder="不限" style="width: 100%" />
                  <el-time-picker v-else v-model="aq.config.max" value-format="HH:mm" placeholder="不限" style="width: 100%" />
                </div>
              </template>

              <!-- 矩阵填空 -->
              <template v-else-if="activeQuestion.type === 'matrix_fill'">
                <div class="field">
                  <label class="field-label">行标题</label>
                  <ItemsEditor v-model="aq.config.rows" label-prefix="行" id-prefix="r" :locked-ids="survey.used_ids" :min-items="1" />
                </div>
                <div class="field">
                  <label class="field-label">列标题</label>
                  <ItemsEditor v-model="aq.config.columns" label-prefix="列" id-prefix="c" :locked-ids="survey.used_ids" :min-items="1" />
                </div>
              </template>

              <!-- 矩阵单选 / 多选 -->
              <template v-else-if="activeQuestion.type === 'matrix_single' || activeQuestion.type === 'matrix_multi'">
                <div class="field">
                  <label class="field-label">行标题</label>
                  <ItemsEditor v-model="aq.config.rows" label-prefix="行" id-prefix="r" :locked-ids="survey.used_ids" :min-items="1" />
                </div>
                <div class="field">
                  <label class="field-label">列选项</label>
                  <ItemsEditor v-model="aq.config.options" label-prefix="选项" id-prefix="c" :locked-ids="survey.used_ids" :min-items="1" />
                </div>
              </template>

              <!-- 表格填空 -->
              <template v-else-if="activeQuestion.type === 'table_fill'">
                <div class="field">
                  <label class="field-label">表头列</label>
                  <ItemsEditor v-model="aq.config.columns" label-prefix="列" id-prefix="c" :locked-ids="survey.used_ids" :min-items="1" />
                </div>
                <div class="field">
                  <label class="field-label">行</label>
                  <ItemsEditor v-model="aq.config.rows" label-prefix="行" id-prefix="r" :locked-ids="survey.used_ids" :min-items="1" />
                </div>
              </template>

              <!-- 表格下拉框 -->
              <template v-else-if="activeQuestion.type === 'table_dropdown'">
                <div class="field">
                  <label class="field-label">行</label>
                  <ItemsEditor v-model="aq.config.rows" label-prefix="行" id-prefix="r" :locked-ids="survey.used_ids" :min-items="1" />
                </div>
                <div class="field">
                  <label class="field-label">列与列内下拉选项</label>
                  <div class="col-list">
                    <div v-for="(col, ci) in aq.config.columns" :key="col.id" class="sub-card" :class="{ 'col-hidden': col.is_hidden }">
                      <div class="flex gap-6">
                        <span class="col-dot">{{ ci + 1 }}</span>
                        <el-input v-model="col.label" size="small" :placeholder="`列${ci + 1}`" />
                        <el-button size="small" text class="icon-btn" :title="col.is_hidden ? '恢复显示' : '隐藏'" @click="col.is_hidden = !col.is_hidden">
                          <el-icon><component :is="col.is_hidden ? 'View' : 'Hide'" /></el-icon>
                        </el-button>
                        <span v-if="usedSet.has(col.id)" class="lock-ic" title="已被作答，只能隐藏不能删除"><el-icon><Lock /></el-icon></span>
                        <el-button v-else size="small" text class="icon-btn danger" :disabled="aq.config.columns.length <= 1" @click="removeColumn(ci)">
                          <el-icon><Delete /></el-icon>
                        </el-button>
                      </div>
                      <ItemsEditor v-model="col.options" label-prefix="选项" id-prefix="o" :locked-ids="survey.used_ids" :min-items="1" />
                    </div>
                  </div>
                  <el-button size="small" plain class="add-blank-btn" @click="addColumn">
                    <el-icon><Plus /></el-icon>添加列
                  </el-button>
                </div>
              </template>

              <!-- 标题 / 图片 / 按钮 -->
              <template v-else-if="activeQuestion.type === 'heading'">
                <div class="field">
                  <label class="field-label">标题级别</label>
                  <el-radio-group v-model="aq.config.level">
                    <el-radio-button :value="1">H1</el-radio-button>
                    <el-radio-button :value="2">H2</el-radio-button>
                    <el-radio-button :value="3">H3</el-radio-button>
                  </el-radio-group>
                </div>
              </template>
              <template v-else-if="activeQuestion.type === 'image'">
                <div class="field">
                  <label class="field-label">图片地址 <span class="req-mark">*</span></label>
                  <el-input v-model="aq.config.url" placeholder="https://example.com/image.png" />
                </div>
                <div class="field">
                  <label class="field-label">替代文本（alt）</label>
                  <el-input v-model="aq.config.alt" placeholder="图片加载失败时的说明" />
                </div>
                <div class="muted small-tip">当前暂未开放图片上传，请填写图片的公网 URL 地址。</div>
              </template>
              <template v-else-if="activeQuestion.type === 'button'">
                <div class="field">
                  <label class="field-label">跳转链接 <span class="req-mark">*</span></label>
                  <el-input v-model="aq.config.url" placeholder="https://example.com 或站内问卷链接" />
                </div>
                <div class="field field-inline">
                  <el-switch v-model="aq.config.new_window" />
                  <span>在新窗口打开</span>
                </div>
              </template>
            </template>

            <div class="props-footer">
              <el-button size="small" @click="duplicateQuestion(activeIndex)">
                <el-icon><CopyDocument /></el-icon>复制题目
              </el-button>
              <el-tooltip :content="hasResponses ? '已有答卷，只能隐藏不能删除' : '删除题目'" placement="top">
                <span>
                  <el-button size="small" type="danger" plain :disabled="hasResponses" @click="removeQuestion(activeIndex)">
                    <el-icon><Delete /></el-icon>删除题目
                  </el-button>
                </span>
              </el-tooltip>
            </div>
          </template>

          <!-- 未选中题目：问卷基本信息 -->
          <template v-else>
            <div class="panel-title">问卷信息</div>
            <div class="field">
              <label class="field-label">问卷标题</label>
              <el-input v-model="title" placeholder="请输入问卷标题" maxlength="200" show-word-limit />
            </div>
            <div class="field">
              <label class="field-label">问卷说明</label>
              <el-input v-model="description" type="textarea" :rows="4" placeholder="向填写者介绍本问卷的目的与注意事项" maxlength="1000" show-word-limit />
            </div>
            <div class="field">
              <label class="field-label">问卷类型</label>
              <div class="type-info">
                <el-tag type="info" effect="plain">{{ SURVEY_TYPE_LABELS[survey.type] }}</el-tag>
                <span class="muted small-tip">
                  {{ survey.type === 'normal' ? '支持 15 种题型与结构组件' : survey.type === 'exam' ? '支持自动判分、限时、乱序与人工阅卷' : '展示型页面，由多种区块拼装，访客仅浏览' }}
                </span>
              </div>
            </div>
            <div class="field">
              <label class="field-label">分享链接</label>
              <div class="flex gap-8">
                <el-input :model-value="shareUrl" readonly size="small" />
                <el-button size="small" :disabled="survey.status !== 'published'" @click="shareVisible = true">分享</el-button>
              </div>
              <div class="muted small-tip">
                {{ survey.status === 'published' ? '问卷已发布，可复制链接或二维码分享' : '发布后即可分享给填写者' }}
              </div>
            </div>
            <div v-if="survey.type === 'exam'" class="field">
              <label class="field-label">试卷总分</label>
              <div class="type-info">
                <strong>{{ fmtScore(totalScore) }} 分</strong>
                <span class="muted small-tip">由各题分值自动汇总</span>
              </div>
            </div>
          </template>
        </aside>
      </div>

      <!-- 网页类型：HTML 编辑器 + 实时预览 -->
      <div v-else class="html-workspace">
        <el-alert
          class="html-warning"
          type="warning"
          show-icon
          :closable="false"
          title="网页内容将按 HTML 原样展示给访问者，请勿发布钓鱼、欺诈或违规内容。"
        />
        <div class="html-grid">
          <section class="html-pane card">
            <div class="html-pane-head">
              <span class="pane-title">HTML 编辑</span>
              <div class="pane-meta">
                <el-tag v-if="htmlDirty" size="small" type="warning" effect="plain">未保存</el-tag>
                <span class="html-metrics" :class="{ over: htmlOverLimit }">
                  {{ htmlCharCount.toLocaleString('en-US') }} 字符 / {{ htmlSizeLabel }} / 上限 1.00 MB
                </span>
              </div>
            </div>
            <textarea
              ref="htmlTextarea"
              v-model="htmlContent"
              class="html-editor"
              :class="{ over: htmlOverLimit }"
              spellcheck="false"
              wrap="off"
              autocomplete="off"
              autocorrect="off"
              autocapitalize="off"
              placeholder="在此粘贴或编写完整的 HTML 文档，例如：&#10;<!DOCTYPE html>&#10;<html lang=&quot;zh-CN&quot;>&#10;  …&#10;</html>"
              @input="onHtmlInput"
              @keydown="onEditorKeydown"
            ></textarea>
            <div class="html-pane-foot">
              <span class="muted small">支持完整 HTML / CSS / JavaScript（可引用 CDN 资源），Ctrl / ⌘ + S 保存</span>
              <span v-if="htmlOverLimit" class="over-tip">已超出 1.00 MB 上限，请精简内容后再保存</span>
            </div>
          </section>
          <section class="html-pane card">
            <div class="html-pane-head">
              <span class="pane-title">预览</span>
              <span class="muted small">实时预览，脚本与样式在沙箱中运行</span>
            </div>
            <div class="html-preview-wrap">
              <iframe
                v-if="previewHtml.trim()"
                class="html-preview-frame"
                :srcdoc="previewSrcdoc"
                sandbox="allow-scripts allow-forms allow-popups allow-popups-to-escape-sandbox allow-modals allow-downloads"
                title="网页预览"
              ></iframe>
              <div v-else class="html-preview-empty muted">
                <div class="empty-emoji-sm">🌐</div>
                <div>在左侧输入 HTML 后，这里会显示实时预览</div>
              </div>
            </div>
          </section>
        </div>
        <div class="html-tip card">
          <el-icon><InfoFilled /></el-icon>
          <span>
            访问者打开分享链接 <code>/f/{{ survey.slug }}</code> 时，看到的就是这份 HTML 渲染出的完整页面（无作答与统计）。外链资源请使用完整的 https 地址，图片等资源体积计入 1.00 MB 上限。
          </span>
        </div>
      </div>

      <!-- 设置弹窗 -->
      <el-dialog v-model="settingsVisible" title="问卷设置" width="500px" align-center destroy-on-close>
        <div class="settings-body">
          <template v-if="survey.type === 'normal'">
            <div class="field">
              <label class="field-label">提交成功提示文案</label>
              <el-input v-model="settingsForm.submit_text" type="textarea" :rows="3" placeholder="感谢您的参与！" maxlength="200" />
            </div>
          </template>
          <template v-else-if="survey.type === 'exam'">
            <div class="field">
              <label class="field-label">考试时长（分钟）</label>
              <el-input-number v-model="settingsForm.duration_minutes" :min="0" :max="600" :step="5" controls-position="right" />
              <div class="muted small-tip">设为 0 表示不限时；限时考试从考生点击开始计时，到点自动交卷。</div>
            </div>
            <div class="field">
              <label class="field-label">及格线（分，可选）</label>
              <el-input-number v-model="settingsForm.pass_score" :min="0" :step="1" controls-position="right" />
              <div class="muted small-tip">默认 0 表示不设置及格线，不判定是否及格；设置大于 0 的分数后，总分达到该分数记为及格。当前计分题目总分 {{ fmtScore(totalScore) }} 分。</div>
            </div>
            <div class="setting-switch">
              <div>
                <div class="switch-title">题目乱序</div>
                <div class="muted small-tip">每次开始考试随机打乱题目顺序</div>
              </div>
              <el-switch v-model="settingsForm.shuffle_questions" />
            </div>
            <div class="setting-switch">
              <div>
                <div class="switch-title">选项乱序</div>
                <div class="muted small-tip">随机打乱选择类题目的选项顺序</div>
              </div>
              <el-switch v-model="settingsForm.shuffle_options" />
            </div>
            <div class="setting-switch">
              <div>
                <div class="switch-title">结果页展示得分</div>
                <div class="muted small-tip">考生交卷后可查看总分与每题得分</div>
              </div>
              <el-switch v-model="settingsForm.show_score" />
            </div>
            <div class="setting-switch">
              <div>
                <div class="switch-title">结果页展示正确答案与解析</div>
                <div class="muted small-tip">考生交卷后可查看正确答案、解析与对错</div>
              </div>
              <el-switch v-model="settingsForm.show_answer" />
            </div>
            <el-alert v-if="hasResponses" type="warning" :closable="false" show-icon title="已有答卷：保存设置后会按新规则自动重算已有考试答卷的得分/及格状态。" />
          </template>
          <template v-else>
            <p class="muted">展示型页面无需额外设置，可直接保存并发布。</p>
          </template>
        </div>
        <template #footer>
          <el-button @click="settingsVisible = false">取消</el-button>
          <el-button type="primary" :loading="settingsSaving" @click="saveSettings">保存设置</el-button>
        </template>
      </el-dialog>

      <!-- 预览弹窗 -->
      <el-dialog
        v-model="previewVisible"
        :title="survey.type === 'webpage' ? '网页预览' : '问卷预览'"
        :width="survey.type === 'webpage' ? '92vw' : 'min(860px, 96vw)'"
        top="3vh"
        destroy-on-close
        class="preview-dialog"
      >
        <div v-if="survey.type === 'webpage'" class="web-preview-dialog">
          <iframe
            v-if="previewHtml.trim()"
            class="web-preview-frame"
            :srcdoc="previewSrcdoc"
            sandbox="allow-scripts allow-forms allow-popups allow-popups-to-escape-sandbox allow-modals allow-downloads"
            title="网页预览"
          ></iframe>
          <div v-else class="web-preview-empty muted">暂无 HTML 内容，请先在编辑器中输入网页内容</div>
        </div>
        <div v-else class="preview-wrap" :class="'type-' + survey.type">
          <div class="preview-header">
            <h1>{{ title || '未命名' }}</h1>
            <p v-if="description">{{ description }}</p>
          </div>
          <SurveyRenderer
            v-if="previewVisible"
            :questions="previewQuestions"
            :survey-type="survey.type"
            v-model:answers="previewAnswers"
            preview
          />
        </div>
      </el-dialog>

      <ShareDialog v-model="shareVisible" :url="shareUrl" :title="title" />
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import draggable from 'vuedraggable'
import { surveyApi } from '@/api'
import type { Question, SurveyDetail } from '@/types'
import {
  BLOCK_TYPES,
  NON_ANSWERABLE_TYPES,
  STATUS_LABELS,
  STATUS_TAG_TYPES,
  STRUCTURAL_TYPES,
  SURVEY_TYPE_LABELS,
  TYPE_LABELS,
  fmtScore,
  stripHtml,
} from '@/utils/helpers'
import {
  PALETTE,
  cloneQuestion,
  createQuestion,
  localizeQuestion,
  newId,
} from '@/utils/questionDefaults'
import { injectWebpageBridge } from '@/utils/webpage'
import ItemsEditor from '@/components/editor/ItemsEditor.vue'
import RichTextEditor from '@/components/RichTextEditor.vue'
import ShareDialog from '@/components/ShareDialog.vue'
import SurveyRenderer from '@/components/renderer/SurveyRenderer.vue'

const route = useRoute()
const router = useRouter()
const surveyId = Number(route.params.id)

const loading = ref(true)
const saving = ref(false)
const publishing = ref(false)
const survey = ref<SurveyDetail | null>(null)
const questions = ref<Question[]>([])
const activeKey = ref<string | null>(null)
const title = ref('')
const description = ref('')

const shareVisible = ref(false)
const settingsVisible = ref(false)
const settingsSaving = ref(false)
const settingsForm = reactive<Record<string, any>>({})

const previewVisible = ref(false)
const previewQuestions = ref<Question[]>([])
const previewAnswers = ref<Record<string, any>>({})

// ---------- 网页类型：HTML 内容编辑 ----------
const MAX_HTML_BYTES = 1024 * 1024
const htmlContent = ref('')
const savedHtml = ref('')
const previewHtml = ref('')
const previewSrcdoc = computed(() => injectWebpageBridge(previewHtml.value))
const htmlTextarea = ref<HTMLTextAreaElement | null>(null)
let previewTimer: number | null = null
const htmlBytes = computed(() => new TextEncoder().encode(htmlContent.value).length)
const htmlCharCount = computed(() => htmlContent.value.length)
const htmlOverLimit = computed(() => htmlBytes.value > MAX_HTML_BYTES)
const htmlDirty = computed(() => htmlContent.value !== savedHtml.value)
const htmlSizeLabel = computed(() => `${(htmlBytes.value / 1024).toFixed(1)} KB`)

const hasResponses = computed(() => !!survey.value?.has_responses)
const usedSet = computed(() => new Set(survey.value?.used_ids || []))
const paletteGroups = computed(() => (survey.value ? PALETTE[survey.value.type] : []))
const activeIndex = computed(() => questions.value.findIndex((q) => q._key === activeKey.value))
const activeQuestion = computed<Question | null>(() => (activeIndex.value >= 0 ? questions.value[activeIndex.value] : null))
const aq = computed<Question>(() => activeQuestion.value || ({} as Question))
const answerableCount = computed(() => questions.value.filter((q) => !NON_ANSWERABLE_TYPES.has(q.type)).length)
const totalScore = computed(() => {
  const sum = questions.value
    .filter((q) => !NON_ANSWERABLE_TYPES.has(q.type))
    .reduce((acc, q) => acc + Number(q.score || 0), 0)
  return Math.round(sum * 100) / 100
})
const blanksTotal = computed(() => {
  const blanks = aq.value.config?.blanks
  if (!Array.isArray(blanks)) return 0
  return Math.round(blanks.reduce((s: number, b: any) => s + Number(b.score || 0), 0) * 100) / 100
})
const shareUrl = computed(() => (survey.value ? `${location.origin}/f/${survey.value.slug}` : ''))

function syncFromDetail(data: SurveyDetail, preserveKeys = true) {
  const prevKeys = questions.value.map((q) => q._key)
  const prevActive = activeKey.value
  survey.value = data
  const localized = data.questions.map((q) => localizeQuestion(q))
  if (preserveKeys) {
    localized.forEach((q, i) => {
      if (prevKeys[i]) q._key = prevKeys[i]
    })
  }
  questions.value = localized
  title.value = data.title
  description.value = data.description
  if (prevActive && localized.some((q) => q._key === prevActive)) activeKey.value = prevActive
  else if (!localized.some((q) => q._key === activeKey.value)) activeKey.value = null
}

async function load() {
  loading.value = true
  try {
    const data: SurveyDetail = await surveyApi.get(surveyId)
    syncFromDetail(data, false)
    if (data.type === 'webpage') await loadWebPage()
  } catch (e: any) {
    ElMessage.error(e.message || '加载失败')
    router.replace('/surveys')
  } finally {
    loading.value = false
  }
}

async function loadWebPage() {
  try {
    const page = await surveyApi.getPage(surveyId)
    htmlContent.value = page.html || ''
    savedHtml.value = page.html || ''
    previewHtml.value = page.html || ''
  } catch (e: any) {
    ElMessage.error(e.message || '加载网页内容失败')
  }
}

function schedulePreview() {
  if (previewTimer !== null) window.clearTimeout(previewTimer)
  previewTimer = window.setTimeout(() => {
    previewHtml.value = htmlContent.value
    previewTimer = null
  }, 450)
}

function onHtmlInput() {
  schedulePreview()
}

function insertTab() {
  const ta = htmlTextarea.value
  if (!ta) return
  const text = htmlContent.value
  const start = ta.selectionStart ?? text.length
  const end = ta.selectionEnd ?? start
  htmlContent.value = text.slice(0, start) + '  ' + text.slice(end)
  nextTick(() => {
    ta.selectionStart = ta.selectionEnd = start + 2
  })
  schedulePreview()
}

function onEditorKeydown(e: KeyboardEvent) {
  if (e.key === 'Tab') {
    e.preventDefault()
    insertTab()
  } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
    e.preventDefault()
    saveAll(false)
  }
}

onBeforeUnmount(() => {
  if (previewTimer !== null) window.clearTimeout(previewTimer)
})

onMounted(load)

function goBack() {
  router.push('/surveys')
}

function selectQuestion(key: string) {
  activeKey.value = key
}

function addQuestion(type: string) {
  if (!survey.value) return
  const q = createQuestion(type, survey.value.type)
  questions.value.push(q)
  activeKey.value = q._key!
  nextTick(() => {
    const el = document.querySelector('.q-card.active')
    el?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  })
}

function duplicateQuestion(index: number) {
  if (index < 0) return
  const copy = cloneQuestion(questions.value[index])
  questions.value.splice(index + 1, 0, copy)
  activeKey.value = copy._key!
  ElMessage.success('已复制题目')
}

function removeQuestion(index: number) {
  if (index < 0 || hasResponses.value) return
  const removed = questions.value[index]
  questions.value.splice(index, 1)
  if (removed._key === activeKey.value) {
    const next = questions.value[index] || questions.value[index - 1]
    activeKey.value = next ? next._key! : null
  }
}

function isAnswerable(type: string) {
  return !NON_ANSWERABLE_TYPES.has(type)
}

function contentLabel(type: string) {
  const map: Record<string, string> = {
    heading: '标题内容',
    richtext: '富文本内容',
    paragraph: '说明内容',
    image: '图片说明（可选）',
    button: '按钮文案',
    fill_blank: '题干',
    essay: '题干',
    true_false: '题干',
  }
  return map[type] || '题干'
}

function visibleItems(items: any) {
  return (items || []).filter((it: any) => it && !it.is_hidden)
}

function cardTypeLabel(el: Question, index: number) {
  if (STRUCTURAL_TYPES.has(el.type) || BLOCK_TYPES.has(el.type)) return TYPE_LABELS[el.type] || el.type
  const n = questions.value.slice(0, index + 1).filter((q) => !NON_ANSWERABLE_TYPES.has(q.type)).length
  return `Q${n} · ${TYPE_LABELS[el.type] || el.type}`
}

function cardTitle(el: Question) {
  if (el.type === 'page_break') return '—— 分页线：以下内容将在下一页展示 ——'
  if (el.type === 'divider') return '—— 分割线 ——'
  if (el.type === 'image') return el.config?.url ? `[图片] ${el.config.url}` : '（图片地址未设置）'
  if (el.type === 'paragraph' || el.type === 'richtext') return stripHtml(el.title) || '（内容为空）'
  if (el.type === 'button') return el.title || '（按钮文字为空）'
  return el.title || '（未填写题干）'
}

function hasInlineOptions(type: string) {
  return ['single_choice', 'multi_choice', 'dropdown', 'ranking', 'true_false'].includes(type)
}

function visibleOpts(el: Question) {
  return visibleItems(el.config?.options)
}

// ---------- 正确答案 ----------
function correctSingle(): string {
  return aq.value.correct_answer?.answer || ''
}
function correctMulti(): string[] {
  const a = aq.value.correct_answer?.answer
  return Array.isArray(a) ? a : []
}
function setCorrect(v: any) {
  aq.value.correct_answer = { ...(aq.value.correct_answer || {}), answer: v }
}

// ---------- 填空题 ----------
function syncBlankScores() {
  const blanks = aq.value.config?.blanks
  if (!Array.isArray(blanks)) return
  aq.value.score = Math.round(blanks.reduce((s: number, b: any) => s + Number(b.score || 0), 0) * 100) / 100
}
function addBlank() {
  if (!aq.value.config) return
  if (!Array.isArray(aq.value.config.blanks)) aq.value.config.blanks = []
  const n = aq.value.config.blanks.length + 1
  aq.value.config.blanks.push({
    id: newId('b'),
    placeholder: `第 ${n} 空`,
    answer: '',
    match: 'exact',
    ignore_case: false,
    score: 5,
  })
  syncBlankScores()
}
function removeBlank(idx: number) {
  const blanks = aq.value.config?.blanks
  if (!Array.isArray(blanks) || blanks.length <= 1) return
  blanks.splice(idx, 1)
  syncBlankScores()
}

// ---------- 表格下拉列 ----------
function addColumn() {
  if (!aq.value.config) return
  if (!Array.isArray(aq.value.config.columns)) aq.value.config.columns = []
  aq.value.config.columns.push({
    id: newId('c'),
    label: `列${aq.value.config.columns.length + 1}`,
    is_hidden: false,
    options: [
      { id: newId('o'), label: '选项1', is_hidden: false },
      { id: newId('o'), label: '选项2', is_hidden: false },
    ],
  })
}
function removeColumn(idx: number) {
  const cols = aq.value.config?.columns
  if (!Array.isArray(cols) || cols.length <= 1) return
  cols.splice(idx, 1)
}

// ---------- 保存 / 发布 ----------
function normalizeBeforeSave() {
  for (const q of questions.value) {
    if (q.type === 'fill_blank' && Array.isArray(q.config?.blanks)) {
      q.score = Math.round(q.config.blanks.reduce((s: number, b: any) => s + Number(b.score || 0), 0) * 100) / 100
    }
  }
}

async function saveWebpage(silent = false): Promise<boolean> {
  if (!survey.value || saving.value || publishing.value) return false
  if (!title.value.trim()) {
    ElMessage.warning('请填写网页标题')
    return false
  }
  if (htmlOverLimit.value) {
    ElMessage.error(`HTML 内容超过 1.00 MB 上限（当前 ${(htmlBytes.value / 1024).toFixed(1)} KB），请精简后再保存`)
    return false
  }
  saving.value = true
  try {
    const data: SurveyDetail = await surveyApi.update(surveyId, {
      title: title.value.trim(),
      description: description.value,
    })
    await surveyApi.updatePage(surveyId, htmlContent.value)
    savedHtml.value = htmlContent.value
    survey.value.title = data.title
    survey.value.description = data.description
    survey.value.updated_at = data.updated_at
    if (!silent) ElMessage.success('保存成功')
    return true
  } catch (e: any) {
    ElMessage.error(e.message || '保存失败')
    return false
  } finally {
    saving.value = false
  }
}

async function saveAll(silent = false): Promise<boolean> {
  if (!survey.value || saving.value || publishing.value) return false
  if (survey.value.type === 'webpage') return saveWebpage(silent)
  if (!title.value.trim()) {
    ElMessage.warning('请填写问卷标题')
    return false
  }
  saving.value = true
  try {
    normalizeBeforeSave()
    await surveyApi.update(surveyId, { title: title.value.trim(), description: description.value })
    const payload = questions.value.map((q) => ({
      id: q.id,
      type: q.type,
      title: q.title,
      description: q.description,
      required: q.required,
      is_hidden: q.is_hidden,
      config: q.config,
      score: Number(q.score || 0),
      correct_answer: q.correct_answer,
      analysis: q.analysis,
    }))
    const data: SurveyDetail = await surveyApi.saveDesign(surveyId, payload)
    syncFromDetail(data)
    if (!silent) ElMessage.success('保存成功')
    return true
  } catch (e: any) {
    ElMessage.error(e.message || '保存失败')
    return false
  } finally {
    saving.value = false
  }
}

async function publishNow() {
  if (!survey.value || publishing.value || saving.value) return
  const ok = await saveAll(true)
  if (!ok) return
  publishing.value = true
  try {
    const data: SurveyDetail =
      survey.value.status === 'closed' ? await surveyApi.reopen(surveyId) : await surveyApi.publish(surveyId)
    syncFromDetail(data)
    ElMessage.success('发布成功，现在可以分享给填写者了')
  } catch (e: any) {
    ElMessage.error(e.message || '发布失败')
  } finally {
    publishing.value = false
  }
}

async function closeNow() {
  try {
    await ElMessageBox.confirm('关闭后填写者将无法继续提交答卷，确定关闭吗？', '关闭问卷', {
      type: 'warning',
      confirmButtonText: '确定关闭',
      cancelButtonText: '取消',
    })
  } catch {
    return
  }
  publishing.value = true
  try {
    const data: SurveyDetail = await surveyApi.close(surveyId)
    if (survey.value) {
      survey.value.status = data.status
      survey.value.closed_at = data.closed_at
    }
    ElMessage.success('问卷已关闭')
  } catch (e: any) {
    ElMessage.error(e.message || '操作失败')
  } finally {
    publishing.value = false
  }
}

// ---------- 设置 ----------
function openSettings() {
  if (!survey.value) return
  Object.keys(settingsForm).forEach((k) => delete settingsForm[k])
  Object.assign(settingsForm, JSON.parse(JSON.stringify(survey.value.settings || {})))
  settingsVisible.value = true
}

async function saveSettings() {
  if (!survey.value) return
  settingsSaving.value = true
  try {
    const data: SurveyDetail = await surveyApi.update(surveyId, { settings: { ...settingsForm } })
    survey.value.settings = data.settings
    survey.value.total_score = data.total_score
    settingsVisible.value = false
    ElMessage.success('设置已保存')
  } catch (e: any) {
    ElMessage.error(e.message || '保存设置失败')
  } finally {
    settingsSaving.value = false
  }
}

// ---------- 预览 ----------
function openPreview() {
  if (survey.value?.type === 'webpage') {
    previewHtml.value = htmlContent.value
    previewVisible.value = true
    return
  }
  previewQuestions.value = JSON.parse(JSON.stringify(questions.value))
  previewAnswers.value = {}
  previewVisible.value = true
}
</script>

<style scoped>
.design-page {
  max-width: 1400px;
  margin: 0 auto;
  padding: 18px 20px 60px;
}
.loading-wrap {
  max-width: 900px;
  margin: 40px auto;
  background: #fff;
  border-radius: 16px;
  padding: 24px;
}
.design-top {
  padding: 12px 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.top-left {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
  min-width: 260px;
}
.back-btn {
  flex: none;
}
.title-input {
  max-width: 360px;
}
.title-input :deep(.el-input__wrapper) {
  box-shadow: none;
  background: transparent;
  padding-left: 4px;
}
.title-input :deep(.el-input__inner) {
  font-size: 17px;
  font-weight: 700;
  color: var(--text-main);
}
.title-input :deep(.el-input__wrapper:hover),
.title-input :deep(.el-input__wrapper.is-focus) {
  background: #f5f7ff;
  box-shadow: 0 0 0 1px var(--brand-400) inset;
}
.top-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.resp-alert {
  margin-top: 12px;
  border-radius: 12px;
}
.design-grid {
  margin-top: 16px;
  display: grid;
  grid-template-columns: 232px minmax(0, 1fr) 360px;
  gap: 16px;
  align-items: start;
}
.panel-title {
  font-size: 15px;
  font-weight: 700;
  margin-bottom: 14px;
  color: var(--text-main);
}

/* 左侧 */
.palette {
  padding: 16px 14px;
  position: sticky;
  top: 78px;
  max-height: calc(100vh - 100px);
  overflow-y: auto;
}
.palette-group {
  margin-bottom: 14px;
}
.palette-group-name {
  font-size: 12px;
  color: var(--text-sub);
  margin-bottom: 6px;
  font-weight: 500;
}
.palette-items {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.palette-btn {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  border: 1px solid var(--border-color);
  background: #fff;
  color: #3f4658;
  border-radius: 9px;
  padding: 6px 9px;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.15s;
}
.palette-btn:hover {
  border-color: var(--brand-400);
  color: var(--brand-600);
  background: var(--brand-50);
  transform: translateY(-1px);
}
.palette-btn .el-icon {
  font-size: 12px;
}

/* 中间画布 */
.canvas {
  min-width: 0;
}
.canvas-head {
  margin-bottom: 12px;
  padding: 0 4px;
}
.canvas-title {
  margin: 0 0 4px;
  font-size: 20px;
  word-break: break-word;
}
.canvas-sub {
  font-size: 13px;
}
.q-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.q-card {
  display: flex;
  align-items: stretch;
  gap: 6px;
  padding: 12px 12px 12px 4px;
  cursor: pointer;
  transition: all 0.15s;
  border: 1.5px solid transparent;
  border-radius: 14px;
}
.q-card:hover {
  border-color: #cdd2f5;
  box-shadow: 0 4px 14px rgba(84, 82, 214, 0.08);
}
.q-card.active {
  border-color: var(--brand-500);
  box-shadow: 0 4px 16px rgba(84, 82, 214, 0.14);
}
.q-card.is-hidden {
  opacity: 0.62;
  background: #fafbfc;
}
.q-card.is-divider {
  background: #fbfcff;
}
.q-ghost {
  opacity: 0.35;
  background: #eef1ff;
}
.drag-handle {
  flex: none;
  width: 26px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #b3bacb;
  cursor: grab;
  border-radius: 8px;
}
.drag-handle:hover {
  color: var(--brand-500);
  background: var(--brand-50);
}
.q-card-main {
  flex: 1;
  min-width: 0;
}
.q-card-head {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 5px;
}
.q-type-tag {
  font-size: 12px;
  font-weight: 600;
  color: var(--brand-600);
  background: var(--brand-100);
  padding: 2px 8px;
  border-radius: 6px;
}
.q-card-title {
  font-size: 14px;
  font-weight: 500;
  line-height: 1.55;
  word-break: break-word;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.q-card-opts {
  margin-top: 8px;
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}
.mini-opt {
  font-size: 12px;
  color: var(--text-sub);
  background: #f4f5fa;
  border-radius: 6px;
  padding: 2px 8px;
  max-width: 180px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.q-card-actions {
  flex: none;
  display: flex;
  align-items: flex-start;
  gap: 0;
}
.q-card-actions .el-button {
  padding: 4px;
  color: #8b93a7;
}
.q-card-actions .el-button:hover:not(.is-disabled) {
  color: var(--brand-600);
  background: var(--brand-50);
}
.empty-canvas {
  padding: 60px 20px;
  text-align: center;
}
.empty-emoji {
  font-size: 38px;
  margin-bottom: 8px;
}
.empty-title {
  font-size: 16px;
  font-weight: 600;
  margin-bottom: 6px;
}

/* 右侧属性 */
.props {
  padding: 16px;
  position: sticky;
  top: 78px;
  max-height: calc(100vh - 100px);
  overflow-y: auto;
}
.field {
  margin-bottom: 14px;
}
.field-label {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: #475069;
  margin-bottom: 6px;
}
.field-label .req-mark {
  color: #f56c6c;
}
.field-inline {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
}
.small-tip {
  font-size: 12px;
  line-height: 1.5;
  margin-top: 4px;
}
.hint-block {
  font-size: 13px;
  line-height: 1.7;
  background: #f7f8fd;
  padding: 12px;
  border-radius: 10px;
  margin: 0;
}
.correct-list {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
}
.sub-card {
  border: 1px solid var(--border-color);
  background: #fafbff;
  border-radius: 10px;
  padding: 10px;
  margin-bottom: 8px;
}
.sub-card-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--brand-600);
}
.add-blank-btn {
  border-style: dashed;
  margin-top: 2px;
}
.col-hidden {
  opacity: 0.6;
}
.col-dot {
  flex: none;
  width: 20px;
  height: 20px;
  border-radius: 6px;
  background: #eef0ff;
  color: #5b5bd6;
  font-size: 11px;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.icon-btn {
  padding: 4px;
  margin: 0;
  color: #8b93a7;
}
.icon-btn:hover {
  color: var(--brand-600);
}
.icon-btn.danger:hover {
  color: #e5484d;
}
.lock-ic {
  color: #b0b7c9;
  display: inline-flex;
  padding: 4px;
}
.props-footer {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  margin-top: 20px;
  padding-top: 14px;
  border-top: 1px dashed var(--border-color);
}
.type-info {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

/* 设置弹窗 */
.settings-body {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.setting-switch {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 10px 0;
  border-bottom: 1px dashed #eef0f6;
}
.setting-switch:last-of-type {
  border-bottom: none;
}
.switch-title {
  font-size: 14px;
  font-weight: 500;
}

/* 预览 */
.preview-wrap {
  background: var(--bg-page);
  border-radius: 14px;
  padding: 22px;
  max-height: 74vh;
  overflow-y: auto;
}
.preview-wrap.type-webpage {
  background: #fff;
}
.preview-header {
  text-align: center;
  margin-bottom: 22px;
  padding: 8px 0 6px;
}
.preview-header h1 {
  margin: 0 0 8px;
  font-size: 24px;
}
.preview-header p {
  margin: 0;
  color: var(--text-sub);
  font-size: 14px;
  white-space: pre-wrap;
}

/* 网页类型：HTML 编辑器 + 实时预览 */
.html-workspace {
  margin-top: 16px;
}
.html-warning {
  border-radius: 12px;
  margin-bottom: 12px;
}
.html-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 14px;
  align-items: stretch;
}
.html-pane {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  height: calc(100vh - 230px);
  min-height: 480px;
  padding: 0;
}
.html-pane-head {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 12px 16px;
  border-bottom: 1px solid #eef0f6;
  background: #fff;
  border-radius: 16px 16px 0 0;
}
.pane-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--text-main);
}
.pane-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.html-metrics {
  font-size: 12.5px;
  color: var(--text-sub);
  font-variant-numeric: tabular-nums;
}
.html-metrics.over {
  color: #dc2626;
  font-weight: 600;
}
.html-editor {
  flex: 1;
  width: 100%;
  min-height: 0;
  border: none;
  outline: none;
  resize: none;
  padding: 14px 16px;
  background: #fbfcff;
  color: #1f2430;
  font-family: Consolas, 'Cascadia Code', 'Courier New', monospace;
  font-size: 13px;
  line-height: 1.65;
  white-space: pre;
  overflow: auto;
  tab-size: 2;
}
.html-editor.over {
  background: #fff7f7;
}
.html-editor::placeholder {
  color: #a0a8bd;
}
.html-pane-foot {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 9px 16px;
  border-top: 1px solid #eef0f6;
  background: #fcfcff;
  border-radius: 0 0 16px 16px;
}
.small {
  font-size: 12px;
}
.over-tip {
  font-size: 12px;
  color: #dc2626;
  font-weight: 600;
}
.html-preview-wrap {
  flex: 1;
  min-height: 0;
  background: #ffffff;
}
.html-preview-frame {
  width: 100%;
  height: 100%;
  border: none;
  display: block;
  background: #ffffff;
}
.html-preview-empty {
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  font-size: 13px;
  background: #fafbff;
}
.empty-emoji-sm {
  font-size: 30px;
}
.html-tip {
  margin-top: 12px;
  padding: 12px 16px;
  display: flex;
  align-items: flex-start;
  gap: 8px;
  font-size: 13px;
  color: #4b5565;
  line-height: 1.7;
}
.html-tip .el-icon {
  margin-top: 3px;
  color: var(--brand-500);
  flex: none;
}
.html-tip code {
  background: #eef0ff;
  color: var(--brand-600);
  padding: 1px 6px;
  border-radius: 5px;
  font-size: 12px;
}
.web-preview-dialog {
  height: 82vh;
  background: #fff;
  border-radius: 12px;
  overflow: hidden;
}
.web-preview-frame {
  width: 100%;
  height: 100%;
  border: none;
  display: block;
  background: #fff;
}
.web-preview-empty {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
}

@media (max-width: 1024px) {
  .html-grid {
    grid-template-columns: 1fr;
  }
  .html-pane {
    height: 62vh;
    min-height: 380px;
  }
}
@media (max-width: 1180px) {
  .design-grid {
    grid-template-columns: 200px minmax(0, 1fr) 320px;
  }
}
@media (max-width: 1024px) {
  .design-grid {
    grid-template-columns: 1fr;
  }
  .palette,
  .props {
    position: static;
    max-height: none;
  }
  .palette-items {
    gap: 6px;
  }
  .palette {
    display: flex;
    flex-wrap: wrap;
    gap: 8px 18px;
    padding: 12px;
  }
  .palette .panel-title {
    width: 100%;
    margin-bottom: 0;
  }
  .palette-group {
    margin-bottom: 0;
  }
}
@media (max-width: 640px) {
  .design-page {
    padding: 10px 10px 50px;
  }
  .title-input {
    max-width: none;
  }
  .btn-text {
    display: none;
  }
  .top-actions .el-button {
    padding: 8px 10px;
  }
  .preview-wrap {
    padding: 12px;
  }
}
</style>

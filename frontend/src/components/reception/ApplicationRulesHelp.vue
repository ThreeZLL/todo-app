<script setup lang="ts">
import { computed, ref } from 'vue'
import ruleCatalog from '../../../../shared/reception-review-rules.json'

const props = withDefaults(defineProps<{ kind?: 'application' | 'invoice' | 'menu' | 'alcohol' | 'menu-recognition' | 'application-recognition' | 'invoice-recognition' | 'alcohol-recognition' }>(), { kind: 'application' })
const isRecognition = computed(() => props.kind.endsWith('-recognition'))
const isInvoice = computed(() => props.kind === 'invoice')
const title = computed(() => props.kind === 'invoice-recognition' ? '发票识别规则' : props.kind === 'application-recognition' ? '业务招待申请单识别规则' : props.kind === 'alcohol-recognition' ? '酒水领料单识别规则' : isRecognition.value ? '菜单识别规则' : isInvoice.value ? '发票审核规则' : props.kind === 'menu' ? '菜单审核规则' : props.kind === 'alcohol' ? '酒水领料单审核规则' : '业务招待申请单审核内容与规则')
const titleId = computed(() => `${props.kind}-rules-title`)
const dialog = ref<HTMLDialogElement | null>(null)
const applicationRules = ruleCatalog.rules.filter(r => r.kind === 'application').map(r => [r.title, r.text])
const invoiceRules = ruleCatalog.rules.filter(r => r.kind === 'invoice').map(r => [r.title, r.text])
const invoiceRuleLabels = ruleCatalog.rules.filter(r => r.kind === 'invoice').map(r => r.label)
const crossRuleLabels = ['【I02 发票不早于菜单】', '【I06 销售方与菜单印章】', '【F05 发票与菜单金额】']
const crossRules = [
  ['开票日期与菜单日期是否合理', '对应发票的开票日期与菜单日期比较；早于菜单日期时提示“开票日期早于菜单日期”。'],
  ['菜单盖章名称与发票销售方是否一致', '根据菜单金额匹配发票金额，匹配成功后比较菜单盖章名称与发票销售方；名称不同时提示“菜单盖章名称与发票销售方不一致”，匹配失败时提示“菜单找不到对应发票，菜单盖章名称与发票销售方不一致”。'],
  ['菜单金额与发票金额是否一致', '对应的单张或多张发票价税合计，与对应的单张或多张菜单总应付金额合计比较；金额不同时提示“菜单金额与发票金额不一致”，并列出双方金额及差额。'],
]
const menuRules = ruleCatalog.rules.filter(r => r.kind === 'menu').map(r => [r.title, r.text])
// 与后端审核意见中的规则编号及标题对应；合并说明列出全部相关编号。
const menuRuleLabels = ruleCatalog.rules.filter(r => r.kind === 'menu').map(r => r.label)
const alcoholRules = ruleCatalog.rules.filter(r => r.kind === 'alcohol').map(r => [r.title, r.text])
const alcoholRuleLabels = ruleCatalog.rules.filter(r => r.kind === 'alcohol').map(r => r.label)
// 对应 reception_documents 的识别提示及 Menu 的默认值处理。
const invoiceRecognitionRules = [
  ['整页识别', '逐页读取发票，保留完整识别文字、来源页及备注疑点。只提取原件记载的内容，不根据申请单或菜单补填发票信息。'],
  ['发票号码与代码', '分别读取发票号码和发票代码，按文字记录并保留前导0。有代码的票种才填写发票代码；原件未记载或无法辨认时留空，不用其他编号替代。'],
  ['开票日期', '读取发票明确标注的开票日期，按年-月-日记录；无法辨认时留空，不用接待日期、菜单日期或上传日期替代。'],
  ['购买方名称', '读取购买方栏的完整名称，保留原件文字；不根据预设公司名称自动补齐或替换，模糊部分记录疑点供人工复核。'],
  ['销售方名称', '读取销售方栏的完整名称，与购买方分别记录；不借用菜单饭店名或菜单盖章名称替代。'],
  ['不含税金额、税额及价税合计', '分别读取对应金额，保留小数。三项分别记录，不相互替代，不根据另外两项反推缺失值；明确为0则保留0，空白或无法辨认时留空。'],
  ['签字痕迹', '只统计发票上可辨认的不同人员签字痕迹，记录签字位置及判读说明。印章、打印的开票人姓名和其他材料中的审批名单不计入；无法辨认时不猜测人数，不根据签字推断人员身份。'],
  ['原文及疑点', '保留完整原文，记录字段模糊、缺失及签字判读的不确定之处；不把字段标签或空白内容当作实际值。'],
  ['人工复核', '识别结果可人工核对修改。识别只提取事实，不输出金额一致、日期合理、购买方合规、签字达标或重复报销等审核结论。'],
]
const applicationRecognitionRules = [
  ['整页及续页识别', '逐页读取申请单及续页，保留完整原文、来源页和备注。空白模板行不生成记录；字段标签、必填星号和未选中的候选选项不作为填写内容。'],
  ['基本信息', '按原表对应位置提取申请编号（流程编号）、申请日期、申办部门、申办人、招待事由、招待单位、招待地点、接待联系人和客户联系人。'],
  ['接待日期、用餐时间与餐次', '分别读取接待日期和用餐时间，日期按年-月-日、时间按时:分:秒记录。餐次只读取原件选中项，不在识别时根据用餐时间推定餐次。'],
  ['申请发起时间', '仅在原件明确提供完整申请发起时间时记录。只有申请日期时不补造时间，不用打印时间或其他人员审批时间替代。'],
  ['人数及人员名单', '分别读取招待人数、陪同人数和两类人员名单；逐行记录姓名、职务及明确填写的单位。联系人不自动加入名单，空行不生成人员，不用名单条数覆盖原件填写的人数。'],
  ['接待级别与准备事项', '接待级别读取选中项，员工餐单独记录。迎接地点只记录选中内容；会议室、拍照、会议记录等选项，明确未选中记为否，无法判断记为待确认。'],
  ['各项费用', '预计用餐费用、预计酒水总金额、预计总费用及实际用餐金额分别取对应单元格，单位为元；不相互替代，不自行计算合计。明确填写0则保留0，空白或无法辨认时留空。'],
  ['酒水明细', '逐行提取酒水类型、品牌、单价、数量、备注和合计，分别记录，可人工修改；未知数值留空，空行不生成记录，不把单价直接当作已核实的单瓶售价。'],
  ['住宿与车辆接送', '分别提取住宿安排、住宿地点、住宿人数、住宿预算、接送地点、租车情况和租车预算，不与餐饮费用混用。'],
  ['纪念品', '分别提取纪念品名称、赠送人数和预算金额；缺失内容留空，不根据接待人数推算赠送人数。'],
  ['结算及酒水回库', '提取费用结算部门、酒水回库情况及回库数量；识别时只记录原文，不自动从费用或领用数量中扣减。'],
  ['拟办意见与领导批示', '逐条记录审批节点、人员、完整意见及该条对应的日期时间，跨页续行也需提取。时间按年-月-日T时:分:秒记录，不遗漏原文时间，不借用申请日期、打印时间或其他人员的时间。'],
  ['关联备案及备案统计', '关联流程只读取原文编号和名称，是否属于本次接待留待人工核实。备案状态、人员、时间和意见单独记录，不混入审批记录。'],
  ['接待对象性质', '仅在原文有明确说明时记录接待对象性质和对应文字依据，不根据单位名称推断是否符合制度。'],
  ['缺失信息及人工复核', '无法辨认的内容不猜测；未知日期和数值留空，无法判断的选项记为待确认，并保留疑点。人工核实标识不由识别自动确认；识别只提取原件内容，不输出超标、违规或材料一致性的审核结论。'],
]
const menuRecognitionRules = [
  ['整页识别', '识别主表、侧栏、备注栏中的菜品及收费项目。无法辨认的内容不猜测，除约定默认值外，未知日期和数值留空。'],
  ['菜单组号', '按上传顺序默认编号1、2、3……；同一菜单的续页由人工改为相同组号。'],
  ['菜单饭店名', '读取菜单上明确记载的饭店名称，无法辨认时留空，不借用申请单或发票名称补齐。'],
  ['盖章名称', '读取印章上的名称，与菜单饭店名分别记录；模糊之处注明识别不确定。'],
  ['日期、用餐时间、人数', '按原件逐页读取，日期和时间按标准格式记录；不借用申请单数据补齐，不在识别时合并多页人数。'],
  ['菜品／收费项', '逐项读取菜名及其他收费名称，保留与原件的对应关系，不因名称模糊而自行补造菜品。'],
  ['数量', '读取明确标注的数量，保留小数；没有明确数量时默认1，并在原文依据中注明默认值。'],
  ['计价单位', '读取份、斤、瓶、位等原文单位；没有明确单位时默认份，并在原文依据中注明默认值。'],
  ['单价与行金额', '分别读取原件中的单价和行金额，二者不能混用。单价未识别到时留空，仍保留识别到的行金额；单价、数量、行金额均可人工修改，修改单价或数量不会强制覆盖行金额。'],
  ['原文位置／判断依据', '记录项目所在位置、对应原文、默认值及不确定原因，便于对照原图复核。'],
  ['优惠／抹零金额', '读取原件明确金额；未识别到时默认0。'],
  ['菜单总金额', '读取原件标注的总金额；续页没有总额时不补算，明细行金额合计不替代原件总金额。'],
  ['食材与消费项目原文', '记录菜名、食材描述、香烟、酒类、饮料、扑克等消费项目及原文位置。保留可能涉及保护动物、名贵高档菜品或禁止项目的文字线索；无法确定的文字注明识别不确定，不输出违规结论或审核状态。'],
]
const alcoholRecognitionRules = [
  ['整页识别', '逐页读取领料单全部内容，保留完整识别文字、来源页和备注；印章、手写批注及涂改也保留文字，不按版式推断未写内容。'],
  ['领用部门', '读取原件明确填写的领用部门；空白或无法辨认时留空，不借用业务招待申请单的申办部门补填。'],
  ['接待单位', '读取原件明确填写的接待单位；关联流程、事由记录在备注中，不替代接待单位；不借用申请单、菜单或发票信息补齐，不凭日期或单位名称推断对应关系。'],
  ['领用日期', '读取原件标注的领用日期，按年-月-日记录；无法辨认时留空，不用接待日期、申请日期或上传日期替代。'],
  ['品种、领用数量与退回数量', '读取原件明确填写的品种、领用数量、退回数量；退回数量只按原件记录，识别阶段不冲减领用数量，净领用量由审核规则计算；不借用申请单、菜单或发票信息补齐。'],
  ['缺失信息及疑点', '无法辨认的内容不猜测，未知日期和数值留空并记录疑点位置；不把字段标签、空白栏或勾选痕迹当作实际值。'],
]
const hasAuditLabels = computed(() => ['application', 'invoice', 'menu', 'alcohol'].includes(props.kind))
const auditLabels = computed(() => props.kind === 'menu' ? menuRuleLabels : props.kind === 'invoice' ? invoiceRuleLabels : props.kind === 'alcohol' ? alcoholRuleLabels : applicationRules.map(([name], index) => `【AP${String(index + 1).padStart(2, '0')} ${name}】`))
const rules = computed(() => props.kind === 'invoice-recognition' ? invoiceRecognitionRules : props.kind === 'application-recognition' ? applicationRecognitionRules : props.kind === 'alcohol-recognition' ? alcoholRecognitionRules : isRecognition.value ? menuRecognitionRules : isInvoice.value ? invoiceRules : props.kind === 'menu' ? menuRules : props.kind === 'alcohol' ? alcoholRules : applicationRules)

</script>

<template>
  <button type="button" class="rules-help" :aria-label="`查看${title}`" :title="`查看${title}`" @click="dialog?.showModal()">❓</button>
  <Teleport to="body">
    <dialog ref="dialog" class="application-rules-dialog" :aria-labelledby="titleId" @click="($event.target === dialog) && dialog?.close()">
      <header>
        <h2 :id="titleId">{{ title }}</h2>
        <button type="button" class="ui-btn" autofocus :aria-label="`关闭${title}`" @click="dialog?.close()">关闭</button>
      </header>
      <div class="rules-content">
        <p v-if="props.kind === 'application'">最新确认口径 · 共16项。以人工复核并保存后的完整申请信息为依据，多页合并后统一审核。</p>
        <p v-if="isInvoice">发票单项审核执行以下6项检查。每张发票分别复核保存，全部有效发票页确认后自动生成审核意见。</p>
        <p v-if="props.kind === 'alcohol-recognition'">识别只提取领料单原件事实，不输出完整性、归属、重复领用或限价等审核结论；是否合规由酒水领料单审核规则判断。</p>
        <p v-if="props.kind === 'alcohol'">按酒水库维护的品种、规格、容量与售价判断；酒水库无记录时待核实。酒水与申请单一致性（C10）在整体审核执行。</p>
        <p v-if="props.kind === 'application'" class="version-note">当前规则版本：2026-10-18.2。历史意见按生成时的规则版本保留，保存并重新审核后应用新规则。</p>
        <div class="rules-table-wrap" tabindex="0" :aria-label="title">
          <table>
            <thead><tr><th scope="col">编号</th><th scope="col">{{ isRecognition ? '识别内容' : '审核内容' }}</th><th v-if="hasAuditLabels" scope="col" class="menu-rule-code">审核标识</th><th scope="col">{{ isRecognition ? '识别规则' : '审核规则' }}</th></tr></thead>
            <tbody><tr v-for="([title, rule], index) in rules" :key="title"><td>{{ index + 1 }}</td><th scope="row">{{ title }}</th><td v-if="hasAuditLabels" class="menu-rule-code"><span v-for="label in auditLabels[index]?.match(/【[^】]+】/g)" :key="label" class="menu-rule-label">{{ label }}</span></td><td>{{ rule }}</td></tr></tbody>
          </table>
        </div>
        <template v-if="isInvoice">
          <h3>已移至菜单单项审核</h3>
          <p>以下检查在菜单单项审核执行，整体审核不再重复生成这些检查项。</p>
          <div class="rules-table-wrap" tabindex="0" aria-label="发票跨材料审核规则"><table><thead><tr><th scope="col">编号</th><th scope="col">审核内容</th><th scope="col" class="menu-rule-code">审核标识</th><th scope="col">审核规则</th></tr></thead><tbody><tr v-for="([name, rule], index) in crossRules" :key="name"><td>{{ index + 1 }}</td><th scope="row">{{ name }}</th><td class="menu-rule-code"><span class="menu-rule-label">{{ crossRuleLabels[index] }}</span></td><td>{{ rule }}</td></tr></tbody></table></div>
          <p>审核以人工复核后的数据为依据。未人工确认的材料不能给出通过结论。缺少依据时提示待核实；单项审核通过不代表整体审核或财务审批通过。</p>
        </template>
        <template v-else-if="props.kind === 'application'">
        <h3>执行说明</h3>
        <ul>
          <li>备案例外仅适用于第2项提前一天申请要求，不自动免除第1项申请早于用餐或其他审核要求。</li>
          <li>关联备案需确认属于本次接待并填写核实依据；酒水明细按原件六项记录。酒水限价依据不足时待核实，不能直接把申请单单价当作已核实的单瓶售价。</li>
          <li>预计餐饮费用用于人均标准；预计总费用用于5000元以上董事长审批；纪念品预算按赠送人数单独核对。</li>
          <li>结果分为通过、存在问题、待核实、不适用。上传、字段完整性、多页合并等不单独生成审核意见；必要数据缺失时，对应规则不能判为通过。</li>
          <li>陪餐人数例外、职务等级映射、备案处理方式按已确认业务口径执行，与制度原文分别记录。等级判断不再附加重要商务、外事活动或委托条件。</li>
        </ul>
        </template>
      </div>
    </dialog>
  </Teleport>
</template>

<style scoped>
.rules-help { border:0; background:transparent; cursor:pointer; font-size:18px; padding:6px; border-radius:6px; }
.rules-help:focus-visible { outline:2px solid var(--primary-600); }
.application-rules-dialog { position:fixed; inset:0; margin:auto; padding:0; box-sizing:border-box; width:calc(100vw - 48px); max-width:1600px; height:calc(100dvh - 48px); max-height:calc(100dvh - 48px); overflow:hidden; border:1px solid var(--gray-200); border-radius:12px; color:var(--gray-800); background:white; }
.application-rules-dialog[open] { display:flex; flex-direction:column; }
.application-rules-dialog::backdrop { background:rgb(0 0 0 / 40%); }
header { flex-shrink:0; background:white; display:flex; align-items:center; justify-content:space-between; gap:16px; padding:16px 20px; border-bottom:1px solid var(--gray-200); }
header button { flex-shrink:0; }
h2 { margin:0; font-size:18px; } .rules-content { flex:1; min-height:0; overflow-y:auto; padding:0 20px 20px; font-size:14px; line-height:1.6; }
.menu-rule-code { width:20%; min-width:180px; }
.menu-rule-label { display:block; margin-bottom:6px; color:var(--primary-700); overflow-wrap:anywhere; }
.version-note { color:var(--gray-600); } .rules-table-wrap { overflow-x:auto; }
table { width:100%; border-collapse:collapse; } th,td { border:1px solid var(--gray-200); padding:10px; text-align:left; vertical-align:top; }
thead { background:var(--gray-50); } tbody th { width:19%; min-width:120px; font-weight:600; } tbody td:first-child { text-align:center; }
li { margin-bottom:8px; } @media(max-width:600px) { .application-rules-dialog { width:calc(100vw - 16px); height:calc(100dvh - 16px); max-height:calc(100dvh - 16px); } header { padding:12px; } .rules-content { padding:0 12px 12px; } th,td { padding:6px; } }
</style>

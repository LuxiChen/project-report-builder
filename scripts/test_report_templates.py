"""Regressions for observed planner/layout loss; no customer assets or browser dependency."""
import unittest
from html.parser import HTMLParser
from plan_pages import make_page, infer_type, image_text, bind_render, masterplan_inputs, plan_thinking_group, settings_for
from report_templates import render_rendering, render_masterplan, render_planning, render_grid, render_vision, render_concept, render_table, render_design_thinking, render_analysis, table_markup
from report_components import esc
from validate_report import DeckParser
from build_report import navigation_html

class Copier:
    def copy(self,item):return item.get('target','') if item else 'data:image/gif;base64,R0lGODlhAQABAAAAACw='

class TemplateTests(unittest.TestCase):
    def test_explicit_types_do_not_become_analysis(self):
        for name,kind in [('全幅效果图','render'),('左右图文','render'),('总平面图','masterplan'),('多图网格','grid')]:
            self.assertEqual(infer_type('','',{'版式':name},[],[]),kind)

    def test_caption_bound_to_exact_image(self):
        blocks={'单图结论':[{'text':'东侧图：东侧结论\n西侧图：西侧结论'}],'图片说明':[{'text':'东侧图：VIEW: EAST | FOCUS: ARRIVAL'}]}
        q=make_page('render','','','东侧图',images=[{'alt':'东侧图','target':'east.jpg'}])
        queue=[];bind_render(q,blocks,queue)
        self.assertEqual((q['conclusion'],q['view'],q['focus']),('东侧结论','EAST','ARRIVAL'))
        self.assertFalse(queue)

    def test_missing_render_copy_is_bounded_exception(self):
        q=make_page('render','','','东侧图',images=[{'alt':'东侧图','target':'east.jpg'}]);queue=[]
        bind_render(q,{'单图结论':[{'text':'自动填充'}]},queue)
        self.assertEqual(queue[0]['code'],'render-copy');self.assertEqual(q['conclusion'],'')

    def test_render_contract_and_balanced_deck(self):
        for ratio,variant in [(1.8,'top'),(1,'side'),(.7,'side')]:
            q=make_page('render','','','展示',images=[{'target':'image.jpg','aspectRatio':ratio}],view='EAST',focus='ARRIVAL')
            html=render_rendering(q,3,4,Copier())
            self.assertIn(f'render-stage {variant} report-render',html)
            self.assertIn('>VIEW<',html);self.assertIn('>FOCUS<',html);self.assertIn('data-animate="image-hero"',html)
            parser=DeckParser();parser.feed('<div id="deck">'+html+'</div><section class="slide" data-layout="NO"></section>')
            self.assertEqual(len(parser.slides),1);self.assertFalse(parser.in_deck)

    def test_body_uses_two_line_chapter_and_title_heading(self):
        page = make_page(
            "analysis", "02 产业与市场研判", "02.01 产业基础", "精密制造产业链",
            chapterEn="INDUSTRY & MARKET ANALYSIS", sectionEn="INDUSTRIAL CONTEXT",
            titleEn="PAGE-SPECIFIC ENGLISH",
        )
        markup = render_analysis(page, 3, 4, Copier())
        chapter = markup.index("产业与市场研判</span>")
        title = markup.index('<h2 class="arch-title">精密制造产业链</h2>')
        self.assertLess(chapter, title)
        self.assertIn('compact-body-heading', markup)
        self.assertNotIn('INDUSTRIAL CONTEXT', markup)
        self.assertIn('<span lang="en"> / INDUSTRY &amp; MARKET ANALYSIS</span>', markup)
        self.assertNotIn("PAGE-SPECIFIC ENGLISH", markup)

    def test_rendering_ignores_body_heading_fields(self):
        for ratio in (1.8, 1.0):
            page = make_page(
                "render", "04 方案设计", "04.01 效果图", "园区鸟瞰",
                titleEn="PARK AERIAL", images=[{"target": "aerial.jpg", "aspectRatio": ratio}],
                view="AERIAL VIEW", focus="COURTYARD",
            )
            original = render_rendering(page, 3, 4, Copier())
            page.update(chapterEn="SCHEME DESIGN", sectionEn="DESIGN VISUALIZATIONS")
            self.assertEqual(render_rendering(page, 3, 4, Copier()), original)

    def test_masterplan_keeps_drawing_index_and_notes(self):
        q=make_page('masterplan','','','总平面',images=[{'target':'plan.jpg'}],metrics=[{'label':'总用地面积','value':'1,234.00','unit':'m²'}],points=['原始要点'],table={'headers':['指标','方案值'],'rows':[['高度','99.50']]})
        html=render_masterplan(q,3,4,Copier())
        for value in ['plan.jpg','1,234.00','99.50','原始要点','technical-index-table','data-table-scroll','data-map-action="drag"','SITE AREA']:self.assertIn(value,html)

    def test_table_image_not_discarded(self):
        q=make_page('masterplan','','','总平面',images=[{'alt':'总平面图','target':'plan.jpg'},{'alt':'经济技术指标','target':'index.png'}]);queue=[]
        masterplan_inputs(q,[],queue)
        self.assertEqual(q['images'][0]['target'],'plan.jpg');self.assertEqual(q['attachments'][0]['target'],'index.png');self.assertEqual(queue[0]['code'],'masterplan-table')

    def test_grid_does_not_drop_images(self):
        q=make_page('grid','','','分析',images=[{'target':f'{i}.jpg'} for i in range(3)])
        html=render_grid(q,3,4,Copier())
        self.assertEqual(html.count('<img '),3)

    def test_vision_text_and_image_animate_independently(self):
        q=make_page('vision3','','','愿景',images=[{'target':f'{i}.jpg'} for i in range(3)])
        html=render_vision(q,3,4,Copier())
        self.assertEqual(html.count('data-anim="vision-image"'),3);self.assertEqual(html.count('data-anim="vision-caption"'),3);self.assertNotIn('<figure data-anim=',html)

    def test_eight_character_concept_two_lines(self):
        q=make_page('concept','','','山水云阶 未来之城')
        html=render_concept(q,3,4,Copier());self.assertIn('<span>山水云阶</span><span>未来之城</span>',html)

    def test_numeric_zero_and_merged_cells_preserved(self):
        self.assertEqual(esc(0),'0')
        html=table_markup({'headers':['项目','值'],'rows':[[{'value':'合并','rowspan':2},0],['4.50']]})
        self.assertIn('rowspan="2"',html);self.assertIn('>0<',html);self.assertIn('>4.50<',html)

    def test_multiple_finance_tables_share_scroll_region(self):
        parser=DeckParser();parser.feed('<div id="deck"><section class="slide"><div data-table-scroll><table></table><table></table></div></section></div>')
        self.assertEqual(parser.tables,2);self.assertEqual(parser.uncontained_tables,0)

    def test_finance_summary_and_all_sections(self):
        q=make_page('finance','','','资金测算',metrics=[{'label':'总投入','value':'4.50','unit':'亿元'}],tables=[{'title':'投资估算','headers':['名称','方案值'],'rows':[['投资','4.50']]},{'title':'资金平衡','headers':['名称','方案值'],'rows':[['周期','12.4']]}])
        html=render_table(q,3,4)
        self.assertIn('class="finance-kpi"',html);self.assertIn('class="estimate-block balance"',html);self.assertEqual(html.count('<table '),2)

    def test_planning_keeps_attached_table(self):
        q=make_page('planning','','','规划条件',images=[{'target':'plan.jpg'}],table={'headers':['指标','规划值'],'rows':[['高度','99.50']]})
        html=render_planning(q,3,4,Copier());self.assertIn('99.50',html);self.assertIn('technical-index-table',html)

    def test_index_target_follows_actual_contents(self):
        self.assertIn('data-chapter-target="0"',navigation_html([],0))
        self.assertNotIn('chapter-index',navigation_html([],None))

    def test_thinking_preserves_full_image_and_centered_default(self):
        q=make_page('design-thinking','','','门户地标',images=[{'target':'diagram.jpg','aspectRatio':1.414}],conclusion='回应到达方向')
        html=render_design_thinking(q,3,4,Copier())
        parser=DeckParser();parser.feed('<div id="deck">'+html+'</div>')
        self.assertEqual(len(parser.slides),1)
        self.assertIn('analysis-image-plane',html);self.assertIn('analysis-thought-copy',html)
        self.assertNotIn('advanced-analysis-copy',html);self.assertNotIn('embedded-title-mask',html);self.assertNotIn('38vw',html)
        self.assertIn('diagram.jpg',html);self.assertIn('回应到达方向',html)

    def test_thinking_multiple_images_bind_individual_copy(self):
        images=[{'target':'a.jpg','alt':'门户'},{'target':'b.jpg','alt':'双轴'}]
        blocks={'单图结论':[{'bullets':['门户：回应站前','双轴：延续规划']}]}
        queue=[];pages=plan_thinking_group('设计','设计思考','思考',images,blocks,{},queue)
        self.assertEqual([p['images'][0]['target'] for p in pages],['a.jpg','b.jpg'])
        self.assertEqual([p['conclusion'] for p in pages],['回应站前','延续规划'])
        self.assertEqual(len({p['id'] for p in pages}),2);self.assertEqual(len(queue),2)

    def test_thinking_safe_areas_are_device_specific(self):
        settings=settings_for({'页面设置':[{'directives':{'安全区':'[5vw, 6vh, 80vw]','安全区-手机竖屏':'[3vw, 8vh, 94vw]'}}]})
        q=make_page('design-thinking','','','思考',settings=settings)
        html=render_design_thinking(q,3,4,Copier())
        self.assertIn('--thought-left:5vw',html);self.assertIn('--thought-mobile-left:3vw',html);self.assertIn('--analysis-copy-top-mobile:8vh',html)

    def test_single_analysis_alias_and_structure(self):
        self.assertEqual(infer_type('','',{'版式':'单图分析'},[],[]),'analysis')
        q=make_page('analysis','','','造型策略',images=[{'target':'form.jpg'}],conclusion='整体协调',body='补充说明')
        html=render_analysis(q,3,4,Copier())
        for value in ['source-analysis report-analysis-image','analysis-note','technical-head','form.jpg','整体协调','补充说明']:self.assertIn(value,html)

    def test_planning_aliases_select_the_same_template(self):
        for name in ['上位规划','规划条件']:
            with self.subTest(name=name):
                for chapter,group,settings,links in [('',name,{},[]),('',name+'及控制指标',{},[{'target':'controls.pdf'}]),(name,'地块控制',{},[]),('','地块控制',{'版式':name},[])]:
                    kind=infer_type(chapter,group,settings,[],links)
                    self.assertEqual(kind,'planning')
                    q=make_page(kind,chapter,group,name,images=[{'target':'planning.jpg'}],metrics=[{'label':'限高','value':'80','unit':'m'}],points=['沿街退界要求'])
                    self.assertEqual(q['layout'],'S25')
                    html=render_planning(q,3,4,Copier())
                    for value in ['metric-layout planning-reframe','planning.jpg','80','沿街退界要求']:self.assertIn(value,html)

    def test_explicit_layout_still_overrides_planning_chapter(self):
        self.assertEqual(infer_type('上位规划','区位分析',{'版式':'单图分析'},[],[]),'analysis')

if __name__=='__main__':unittest.main()

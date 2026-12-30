<?php
const ABSPATH = '/test/';
function add_action(...$a){} function add_shortcode(...$a){} function esc_attr($s){return htmlspecialchars($s,ENT_QUOTES);} function esc_html($s){return htmlspecialchars($s,ENT_QUOTES);} function esc_url($s){return htmlspecialchars($s,ENT_QUOTES);} function get_option($k,$d){return ['integration'=>str_repeat('a',32)];} function add_settings_error(...$a){}
require __DIR__.'/canary-connect/canary-connect.php';
function check($ok){if(!$ok){fwrite(STDERR,"FAIL\n");exit(1);}}
$id=str_repeat('a',32);$w='0x'.str_repeat('1',40);
check(strpos(canary_connect_markup(['integration'=>$id,'placement'=>'floating']),'?integration='.$id)!==false);
check(strpos(canary_connect_markup(['wallet'=>$w]),'?to='.$w)!==false);
check(canary_connect_markup(['integration'=>$id,'wallet'=>$w])==='');
check(canary_connect_markup(['wallet'=>'javascript:alert(1)'])==='');
check(canary_connect_markup(['wallet'=>'0x'.str_repeat('0',40)])==='');
check(strpos(canary_connect_markup([]),'rel="noopener noreferrer"')!==false);
check(canary_connect_sanitize(['integration'=>'evil','enabled'=>1])===['integration'=>$id]);
check(canary_connect_sanitize(['integration'=>'','enabled'=>1])['enabled']===0);
echo "8 helper checks passed\n";

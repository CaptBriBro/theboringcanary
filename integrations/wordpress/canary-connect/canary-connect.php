<?php
/**
 * Plugin Name: Canary Connect
 * Description: Add a wallet messaging link to your site. Authentication takes place on theboringcanary, not WordPress.
 * Version: 0.22.0
 * Requires PHP: 7.4
 * License: GPL-2.0-or-later
 */
if (!defined('ABSPATH')) exit;
const CANARY_CONNECT_ORIGIN = 'https://theboringcanary.com';
function canary_connect_markup($a) {
    $integration = strtolower(trim((string)($a['integration'] ?? '')));
    $wallet = strtolower(trim((string)($a['wallet'] ?? '')));
    if (($integration !== '' && !preg_match('/\A[a-f0-9]{32}\z/', $integration)) || ($wallet !== '' && (!preg_match('/\A0x[a-f0-9]{40}\z/', $wallet) || preg_match('/\A0x0{40}\z/', $wallet))) || ($integration !== '' && $wallet !== '')) return '';
    $url = CANARY_CONNECT_ORIGIN . '/messenger';
    if ($integration !== '') $url .= '?integration=' . rawurlencode($integration);
    elseif ($wallet !== '') $url .= '?to=' . rawurlencode($wallet);
    $classes = 'canary-connect-link';
    if (($a['placement'] ?? '') === 'floating') $classes .= ' canary-connect-floating';
    if (($a['theme'] ?? '') === 'dark') $classes .= ' canary-connect-dark';
    if (($a['side'] ?? '') === 'left') $classes .= ' canary-connect-left';
    $label = ($wallet !== '' || $integration !== '') ? 'Message this wallet' : 'Open wallet inbox';
    return '<a class="' . esc_attr($classes) . '" href="' . esc_url($url) . '" target="_blank" rel="noopener noreferrer" aria-label="' . esc_attr($label . ' on theboringcanary (new tab)') . '"><span aria-hidden="true">◆</span><span>' . esc_html($label) . '<small>THEBORINGCANARY · METAMASK</small></span><span aria-hidden="true">↗</span></a>';
}
function canary_connect_shortcode($attrs = []) {
    return canary_connect_markup(shortcode_atts(['integration'=>'','wallet'=>'','placement'=>'inline','theme'=>'yellow','side'=>'right'], $attrs, 'canary_connect'));
}
add_shortcode('canary_connect', 'canary_connect_shortcode');
add_action('wp_enqueue_scripts', function(){ wp_enqueue_style('canary-connect', plugins_url('canary-connect.css', __FILE__), [], '0.22.0'); });
function canary_connect_sanitize($v) {
    if (!is_array($v)) return [];
    $id = strtolower(trim((string)($v['integration'] ?? '')));
    if ($id !== '' && !preg_match('/\A[a-f0-9]{32}\z/', $id)) { add_settings_error('canary_connect_options','invalid_id','Invalid integration ID. Previous settings retained.'); return get_option('canary_connect_options',[]); }
    return ['integration'=>$id,'enabled'=>!empty($v['enabled']) && $id !== '' ? 1:0,'theme'=>($v['theme']??'')==='dark'?'dark':'yellow','side'=>($v['side']??'')==='left'?'left':'right'];
}
add_action('admin_init',function(){register_setting('canary_connect_group','canary_connect_options',['type'=>'array','sanitize_callback'=>'canary_connect_sanitize','default'=>[],'show_in_rest'=>false]);});
add_action('admin_menu',function(){add_options_page('Canary Connect','Canary Connect','manage_options','canary-connect','canary_connect_settings');});
function canary_connect_settings(){
    if (!current_user_can('manage_options')) return;
    $o=get_option('canary_connect_options',[]); ?>
    <div class="wrap"><h1>Canary Connect</h1><p>Register your site on theboringcanary, then paste the approved integration ID. Login and messages stay on the official domain.</p>
    <?php settings_errors('canary_connect_options'); ?><form method="post" action="options.php"><?php settings_fields('canary_connect_group'); ?>
    <p><label>Integration ID <input name="canary_connect_options[integration]" maxlength="32" value="<?php echo esc_attr($o['integration']??''); ?>"></label></p>
    <p><label><input type="checkbox" name="canary_connect_options[enabled]" value="1" <?php checked($o['enabled']??0,1); ?>> Enable site-wide floating link</label></p>
    <p><label>Theme <select name="canary_connect_options[theme]"><option value="yellow">Canary yellow</option><option value="dark" <?php selected($o['theme']??'','dark'); ?>>Ink black</option></select></label></p>
    <p><label>Side <select name="canary_connect_options[side]"><option value="right">Right</option><option value="left" <?php selected($o['side']??'','left'); ?>>Left</option></select></label></p>
    <?php submit_button(); ?></form><p>Shortcode: <code>[canary_connect integration="YOUR_APPROVED_ID"]</code></p></div><?php
}
add_action('wp_footer',function(){ $o=get_option('canary_connect_options',[]); if(!empty($o['enabled'])&&!empty($o['integration'])) echo canary_connect_markup(array_merge($o,['placement'=>'floating'])); });

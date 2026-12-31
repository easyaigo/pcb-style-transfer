"""Synthetic USB-C pad and resistor declarations. No PCB or external files required."""
from copy import deepcopy
import json
import unittest

try:
    from cc_observation import observe
except ModuleNotFoundError:
    from scripts.cc_observation import observe


def pad(no, net):
    return dict(no=no, net=net, layer='F.Cu', type='smd')


def resistor(ref, net, ground='GND', value='5k1'):
    return dict(ref=ref, value=value, footprint='Resistor_SMD:R_0402',
                pads=[pad('1', net), pad('2', ground)])


def connector(ref='PORT7', first='/left', second='/right', ground='GND'):
    return dict(ref=ref, value='USB_C_Receptacle_USB2.0', footprint='custom:16P',
                pads=[pad('A5', first), pad('B5', second), pad('A1', ground), pad('A1', ground)])


class TestCCObservation(unittest.TestCase):
    def setUp(self):
        self.port = connector()
        self.a = resistor('RA', '/left', value='5.11k')
        self.b = resistor('RB', '/right', value='5.1 KΩ')
        self.parts = [self.port, self.a, self.b]

    def result(self):
        rows = observe(dict(parts=self.parts))
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_dnp_is_not_installed_evidence(self):
        self.a['dnp'] = True
        self.assertEqual(self.result()['status'], 'incomplete')

    def test_two_branches_order_and_raw_values(self):
        self.b['pads'].reverse()
        before = deepcopy(self.parts)
        row = self.result()
        self.assertEqual(row['status'], 'two_branches')
        self.assertEqual(row['ground_nets'], ['GND'])
        for key, pin, r in [('cc1', 'A5', self.a), ('cc2', 'B5', self.b)]:
            channel = row[key]
            net = '/left' if pin == 'A5' else '/right'
            self.assertEqual(channel, dict(pin=pin, nets=[net],
                            resistors=[dict(ref=r['ref'], value=r['value'], net=net, ground='GND')]))
        self.assertEqual(row, json.loads(json.dumps(row)))
        self.assertFalse({'passed', 'mode', 'role', 'recommended'} & row.keys())
        self.assertEqual(self.parts, before)

    def test_generic_marker_and_contact_aliases(self):
        self.port.update(value='Generic', footprint='Connector_USB:USB-C-SMD_16PIN')
        self.port['pads'] = [pad('CC1', '/left'), pad('B5/CC2', '/right'),
                             pad('A1B12', 'GND'), pad('B1/A12', 'GND')]
        self.assertEqual(self.result()['status'], 'two_branches')
        self.port.update(footprint='OpaquePackage')
        self.assertEqual(self.result()['status'], 'two_branches')

    def test_non_usb_and_bga_are_not_ports(self):
        self.port.update(value='USB controller', footprint='Package_BGA:BGA')
        self.assertEqual(observe(dict(parts=self.parts)), [])
        self.port.update(footprint='Connector_USB:USB_Micro-B', value='Micro USB',
                         pads=[pad(str(i), 'D') for i in range(1, 6)])
        self.assertEqual(observe(dict(parts=self.parts)), [])

    def test_shared_net_preserved_even_when_missing_ground(self):
        self.port['pads'][1]['net'] = '/left'
        self.assertEqual(self.result()['status'], 'shared_net')
        self.port['pads'] = [pad('A5/B5', 'cc')]
        row = self.result()
        self.assertEqual(row['status'], 'shared_net')
        self.assertTrue(any('地脚' in note for note in row['notes']))

    def test_unconnected_and_missing_pins_never_imply_branches(self):
        for net in ('', 'unconnected-(PORT7-CC1)', None):
            self.port['pads'][0]['net'] = self.a['pads'][0]['net'] = net
            self.assertEqual(self.result()['cc1']['nets'], [])
            self.assertEqual(self.result()['status'], 'incomplete')
        self.port['pads'].pop(0)
        self.assertEqual(self.result()['status'], 'incomplete')

    def test_exact_local_ground_and_no_path_through_series_parts(self):
        self.parts[0] = connector(ground='/IO/GND')
        self.parts.append(resistor('RX', 'GND', '/IO/GND'))
        self.assertEqual(self.result()['status'], 'incomplete')
        self.assertEqual(self.result()['cc1']['resistors'], [])
        for r in (self.a, self.b):
            r['pads'][1]['net'] = '/IO/GND'
        self.assertEqual(self.result()['status'], 'two_branches')

    def test_shell_or_other_rail_is_not_confirmed_ground(self):
        self.port['pads'][2:] = [pad('SH', 'GND')]
        self.assertEqual(self.result()['status'], 'incomplete')
        self.port['pads'].append(pad('A1', 'VBUS'))
        self.a['pads'][1]['net'] = self.b['pads'][1]['net'] = 'VBUS'
        self.assertEqual(self.result()['status'], 'ambiguous')

    def test_other_parts_and_noncopper_pads(self):
        for footprint in ('Capacitor_SMD:C_0402', 'Inductor_SMD:L_0402', 'Connector:Jack'):
            self.a['footprint'] = footprint
            self.assertEqual(self.result()['cc1']['resistors'], [])
        self.a['footprint'] = 'Custom:R_0603'
        self.a['pads'][0]['layer'] = ''
        self.assertEqual(self.result()['status'], 'incomplete')
        self.a['pads'][0]['layer'] = 'F.Cu'
        self.a['pads'].append(pad('3', 'GND'))
        self.assertEqual(self.result()['status'], 'incomplete')

    def test_duplicate_pin_conflicts_and_extra_resistor(self):
        self.port['pads'].append(pad('A5', '/left'))
        self.assertEqual(self.result()['status'], 'two_branches')
        self.port['pads'][-1]['net'] = '/other'
        row = self.result()
        self.assertEqual(row['status'], 'ambiguous')
        self.assertEqual(row['cc1']['nets'], ['/left', '/other'])
        self.port['pads'].pop()
        self.parts.append(resistor('extra', '/left'))
        row = self.result()
        self.assertEqual(row['status'], 'ambiguous')
        self.assertEqual(len(row['cc1']['resistors']), 2)

    def test_duplicate_or_missing_refs(self):
        self.a['ref'] = self.b['ref'].lower()
        self.assertEqual(self.result()['status'], 'ambiguous')
        self.a['ref'] = ''
        self.assertEqual(self.result()['status'], 'ambiguous')

    def test_unknown_value_is_kept_without_inference(self):
        for value in ('0', '0R', 'DNP', '', '?'):
            self.a['value'] = value
            row = self.result()
            self.assertEqual(row['status'], 'incomplete')
            self.assertEqual(row['cc1']['resistors'][0]['value'], value)
        self.a['value'] = '10k'
        self.assertEqual(self.result()['status'], 'two_branches')

    def test_multiple_connectors_and_separate_return_nets(self):
        self.parts.extend([connector('J77', '/left2', '/right2', '/B/GND'),
                           resistor('R88', '/left2', '/B/GND')])
        result = observe(dict(parts=self.parts))
        self.assertEqual([(r['ref'], r['status']) for r in result],
                         [('PORT7', 'two_branches'), ('J77', 'incomplete')])
        self.assertEqual(result[1]['cc1']['resistors'][0]['ref'], 'R88')


if __name__ == '__main__':
    unittest.main()
